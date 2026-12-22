"""Offline dashboard fixtures, local tokenizers and mocked SSE only."""
import asyncio
import base64
import gzip
import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from benchmarks.llm import industrial, relaxed, remote, transfer
from benchmarks.llm.datasance import render_remote
from tests.llm.test_remote import fixture


def snapshot():
    return dict(connected=True, replay_id="fixture", machines={
        str(i): dict(machineID=i, telemetry_at="fixture", prediction_at="fixture",
                     telemetry=dict(volt=170.125, rotate=512.9, pressure=98.1, vibration=37.2),
                     rul_hours=float(i*22), last_error={"errorID": "error2"} if i == 2 else None)
        for i in range(1, 4)})


def capture(raw):
    return (b"BEGIN-LLM "+hashlib.sha256(raw).hexdigest().encode()+b"\n"
            + base64.b64encode(gzip.compress(raw))+b"\nEND-LLM\n")


class Industrial(unittest.TestCase):
    def test_guards(self):
        state = snapshot()
        with self.assertRaises(ValueError):
            industrial.prepare(dict(state, connected=False))
        with patch.object(industrial, "counts", return_value={"0.5b": 999, "3b": 999}):
            with self.assertRaisesRegex(ValueError, "overflow"):
                industrial.prepare(state)
        state["machines"]["1"]["rul_hours"] = None
        with self.assertRaisesRegex(ValueError, "three"):
            industrial.prepare(state)

    @patch.object(industrial, "counts", return_value={"0.5b": 130, "3b": 130})
    def test_schedule_and_grading(self, _):
        tasks = industrial.prepare(snapshot())
        self.assertEqual(len(remote.schedule(remote.V2, tasks=tasks)), 25)
        self.assertEqual(sum(t["check"] is None for t in tasks.values()), 9)
        self.assertEqual(tasks["07-latest"]["expected"], "error2")
        self.assertNotIn("rul_hours", tasks["11-absent-rul"]["body"]["context"])
        self.assertTrue(remote.quality(tasks["13-zero"], "0.0"))
        self.assertFalse(remote.quality(tasks["13-zero"], "UNKNOWN"))
        self.assertFalse(remote.quality(tasks["03-voltage"], "170.12"))
        self.assertIsNone(remote.quality(tasks["24-recommend"], "text"))

    @patch.object(industrial, "counts", return_value={"0.5b": 130, "3b": 130})
    def test_relaxed_pair(self, _):
        original = industrial.prepare(snapshot())
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder/"industrial-v2.json").write_text(json.dumps(original))
            with self.assertRaisesRegex(ValueError, "original frozen"):
                remote.workload(remote.RELAXED, folder)
            with patch.object(remote, "FROZEN_SHA", remote.digest(original)), patch.object(remote, "HERE", folder):
                tasks = remote.workload(remote.RELAXED)
                self.assertEqual(remote.workload(remote.V2), original)
                for name, task in tasks.items():
                    limit = 64 if task["check"] else 256
                    self.assertEqual(task, dict(original[name], body=dict(original[name]["body"], max_tokens=limit)))
                lookup = {remote.digest(t["body"]): t for t in tasks.values()}

                async def block(profile):
                    sent = []

                    def respond(req):
                        sent.append(req.content)
                        task = lookup[remote.digest(json.loads(req.content))]
                        raw = fixture(task, profile+str(len(sent)), profile, **remote.runtime(remote.RELAXED))
                        return httpx.Response(200, headers={"Content-Type":"text/event-stream"}, content=raw)

                    path = folder/"raw"/(profile+".jsonl")
                    async with httpx.AsyncClient(base_url="http://fixture.invalid",
                                                 transport=httpx.MockTransport(respond)) as client:
                        with patch.object(asyncio, "sleep"):
                            await remote.run(client, path, remote.RELAXED, "dashboard", profile, timeout=300)
                    rows = transfer.requests(path.read_bytes(), folder)
                    self.assertEqual(len(rows), 25)
                    self.assertTrue(all(r["status"] == "completed" and r["answer"] for r in rows))
                    for change in ({"threads": 1}, {"context":1024}, {"cache_prompt":True}):
                        with self.assertRaises(remote.Failure):
                            transfer.requests(json.dumps(dict(rows[0], **change)).encode(), folder)
                    if profile == "7b":
                        rows[0].pop("second_sha256")
                        with self.assertRaisesRegex(remote.Failure, "model_mismatch"):
                            transfer.requests(json.dumps(rows[0]).encode(), folder)
                    return sent

                (folder/"raw").mkdir()
                self.assertEqual(asyncio.run(block("3b")), asyncio.run(block("7b")))
                render_remote(folder)
                review = json.loads((folder/"review.json").read_text())
                self.assertEqual(len(review), 48)
                self.assertEqual(sum(e["grading"] == "semantic" for e in review), 18)
                self.assertIn("2048 context", (folder/"report.md").read_text())
                with patch.object(relaxed.prior, "REVIEWED", {}):
                    cells = relaxed.outcomes(folder, tasks)
                    self.assertTrue(all(row == ["Pending", "Pending"] for row in cells[15:]))
                    (folder/"semantic.json").write_text(json.dumps({
                        "7b17": {"grade": "Review", "reason": "fixture only"}}))
                    self.assertEqual(relaxed.outcomes(folder, tasks)[15], ["Pending", "Review"])

    @unittest.skipUnless(shutil.which("llama-tokenize") and
                         all(p.path.exists() for p in industrial.PROFILES.values()), "local GGUFs required")
    def test_paired_freeze_import_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/"snapshot.capture"
            src.write_bytes(capture(json.dumps(snapshot()).encode()))
            folder = Path(tmp)/"study"
            industrial.freeze(src, folder)
            tasks = remote.workload(remote.V2, folder)
            for task in tasks.values():
                self.assertEqual(task["budgets"], dict.fromkeys(industrial.PROFILES, task["tokens"]))
            lookup = {remote.digest(t["body"]): t for t in tasks.values()}

            async def block(profile):
                sent = []

                def respond(req):
                    sent.append(req.content)
                    task = lookup[remote.digest(json.loads(req.content))]
                    answer = str(task["expected"]) if task["check"] else "Manual review"
                    raw = fixture(task, str(len(sent)), profile).replace("Türkiye 🔧".encode(), answer.encode())
                    return httpx.Response(200, headers={"Content-Type":"text/event-stream"}, content=raw)

                path = Path(tmp)/"client.jsonl"
                async with httpx.AsyncClient(base_url="http://fixture.invalid",
                                             transport=httpx.MockTransport(respond)) as client:
                    with patch.object(remote, "HERE", folder), patch.object(asyncio, "sleep"):
                        await remote.run(client, path, remote.V2, "dashboard", profile)
                raw = path.read_bytes()
                path.unlink()
                src.write_bytes(capture(raw))
                transfer.restore(src, folder/"raw"/(profile+".jsonl"))
                rows = transfer.requests(raw, folder)
                self.assertEqual(len(rows), 25)
                rows[0]["answer"] = "wrong"
                with self.assertRaisesRegex(ValueError, "score"):
                    transfer.requests(json.dumps(rows[0]).encode(), folder)
                return sent

            self.assertEqual(asyncio.run(block("0.5b")), asyncio.run(block("3b")))
            render_remote(folder)
            review = json.loads((folder/"review.json").read_text())
            self.assertEqual(len(review), 48)
            self.assertEqual(sum(e["quality_pass"] is True for e in review), 30)
