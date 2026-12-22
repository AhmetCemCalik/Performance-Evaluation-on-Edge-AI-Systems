"""Synthetic responses and local terminal transfers only."""
import asyncio
import json
import os
import secrets
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from benchmarks.llm import remote as r, transfer
from benchmarks.llm.datasance import check_protocol, render_remote, window
from llm.gateway.schema import Generation


class Fragmented(httpx.AsyncByteStream):
    def __init__(self, raw):
        self.raw = raw

    async def __aiter__(self):
        for byte in self.raw:
            yield bytes([byte])


def fixture(task, rid, profile="0.5b", **override):
    body = task["body"]
    event = dict(r.PROFILES[profile], **r.RUNTIME, request_id=rid, status="completed",
                 runtime_build="b11429-d81235049", prompt_tokens=task["tokens"],
                 tokenized_prompt_tokens=task["tokens"], completion_tokens=3, ttft_ms=5,
                 gateway_elapsed_ms=21, total_latency_ms=20, decode_tokens_per_second=12)
    event.update(Generation(**body).parameters())
    event.update(override)
    def frame(name, data):
        return ("event: "+name+"\r\ndata: "+json.dumps(data, ensure_ascii=False)+"\r\n\r\n").encode()
    return (frame("metadata", dict(request_id=rid, model=r.PROFILES[profile]["model"],
                                   supplied_context=body.get("context"), output="model_generated"))
            + frame("generated", {"text": "Türkiye 🔧"}) + frame("metrics", event))


class Remote(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.file = self.folder / "test.jsonl"
        self.key = secrets.token_hex()
        self.calls = []
        env = patch.dict(os.environ, {"LLM_API_KEY": self.key, "LLM_GATEWAY_URL":"http://fixture.invalid"})
        env.start()
        self.addCleanup(env.stop)

    async def block(self, responder, profile="0.5b", **opts):
        async def handler(req):
            self.assertEqual(req.url.host, "fixture.invalid")
            self.assertEqual(req.headers["authorization"], "Bearer "+self.key)
            self.calls.append(req.content)
            raw = responder(str(len(self.calls)))
            if type(raw) is int:
                return httpx.Response(raw, text=self.key)
            return httpx.Response(200, headers={"Content-Type":"text/event-stream"}, stream=Fragmented(raw))
        async with r.gateway("dashboard", 10, httpx.MockTransport(handler)) as client:
            with patch.object(asyncio, "sleep") as sleep:
                await r.run(client, self.file, "pilot", "dashboard", profile, **opts)
                if len(self.calls) > 1:
                    sleep.assert_called_with(3)
        self.assertNotIn(self.key, self.file.read_text())
        return transfer.requests(self.file.read_bytes())

    async def test_fragmented_authenticated_timing(self):
        rows = await self.block(lambda rid: fixture(r.TASKS["turkey"], rid))
        self.assertEqual(len(rows), 7)
        self.assertEqual(len(set(self.calls)), 1)
        self.assertEqual(rows[-1]["status"], "completed")
        for row in rows:
            times = [row["client_"+s+"_ms"] for s in ("headers","metadata","first_text","last_text","total")]
            self.assertEqual(times, sorted(times))
            self.assertEqual(row["ttft_ms"],5)
            self.assertTrue(row["stream_complete"])

    async def test_stop_auth(self):
        rows = await self.block(lambda rid: 403)
        self.assertEqual([x["error"] for x in rows],["authorization"])

    async def test_stop_model(self):
        rows = await self.block(lambda rid: fixture(r.TASKS["turkey"],rid,"3b"))
        self.assertEqual([x["error"] for x in rows],["model_mismatch"])

    async def test_same_workload_across_profiles(self):
        a = await self.block(lambda rid: fixture(r.TASKS["turkey"],rid))
        self.file = self.folder / "other.jsonl"
        b = await self.block(lambda rid: fixture(r.TASKS["turkey"],rid,"3b"),profile="3b")
        self.assertEqual(b[0]["status"],"completed")
        self.assertEqual(a[0]["request_sha256"],b[0]["request_sha256"])
        self.assertEqual(len(set(self.calls)),1)

    async def test_gateway_local_and_shared_collector(self):
        from llm.local import collect
        def handler(req):
            self.assertEqual(str(req.url),"http://127.0.0.1:18080/generate")
            return httpx.Response(200,stream=Fragmented(fixture(r.TASKS["turkey"],"local")))
        async with r.gateway("gateway",10,httpx.MockTransport(handler)) as client:
            parts, metrics = await collect(client,Generation(**r.TASKS["turkey"]["body"]))
        self.assertEqual(parts,["Türkiye 🔧"])
        self.assertEqual(metrics["request_id"],"local")

    async def test_stop_config(self):
        rows = await self.block(lambda rid: fixture(r.TASKS["turkey"],rid,threads=2))
        self.assertEqual([x["error"] for x in rows],["runtime_mismatch"])

    async def test_stop_id(self):
        rows = await self.block(lambda rid: fixture(r.TASKS["turkey"],rid,request_id="wrong"))
        self.assertEqual([x["error"] for x in rows],["request_mismatch"])

    async def test_repeated_id_and_partial_import(self):
        rows = await self.block(lambda _: fixture(r.TASKS["turkey"],"duplicate"))
        self.assertEqual([x["error"] for x in rows],[None,"request_mismatch"])

    async def test_bad_token_budget(self):
        rows = await self.block(lambda rid: fixture(r.TASKS["turkey"],rid,prompt_tokens=1024))
        self.assertEqual([x["error"] for x in rows],["token_mismatch"])

    def test_mixed_deadlines(self):
        a = dict(delay_s=3, timeout_s=190, status="completed", run_id="a", planned=1, wave_s=4)
        b = dict(a, run_id="b", timeout_s=300, wave_s=72)
        notes = []
        check_protocol([a, b], notes)
        self.assertIn("190, 300", notes[0])
        for change in (dict(status="failed"), dict(status="cancelled"), dict(planned=2),
                       dict(wave_s=190), dict(delay_s=2)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check_protocol([a, dict(b, **change)], [])

    def test_sampler_fixture(self):
        # Substitute only paths in an in-memory copy, including a missing optional counter.
        files = {"proc/self/cgroup":"0::/", "proc/uptime":"100.23 2", "proc/1/comm":"llama-server",
                 "proc/1/status":"VmRSS: 120 kB", "proc/meminfo":"MemAvailable: 10 kB",
                 "proc/1/stat":"1 (llama-server) S "+"0 "*10+"5 2 "+"0 "*6+"100",
                 "proc/1/cgroup":"0::/", "cg/cgroup.procs":"1",
                 "cg/cpu.stat":"usage_usec 200\nnr_throttled 0\nthrottled_usec 0",
                 "cg/memory.events":"oom 0\noom_kill 0", "cg/memory.current":"131072",
                 "cg/memory.max":"max"}
        for name,value in files.items():
            path = self.folder / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(value+"\n")
        source = (transfer.ROOT/"benchmarks/llm/resources.sh").read_text()
        script = source.replace("/sys/fs/cgroup","./cg").replace("/proc/","./proc/")
        output = subprocess.check_output(["sh","-c",script,"sampler","preflight"],cwd=self.folder)
        sample = transfer.resources(b"\n".join(output.splitlines()[:2]))[0]
        self.assertEqual(sample["rss_bytes"],122880)
        self.assertEqual(sample["container_bytes"],131072)
        self.assertIsNone(sample["lifetime_peak_bytes"])
        self.assertEqual(sample["oom_kill"],0)
        self.assertEqual(sample["scope_verified"],1)
        # Exercise the real shell loop with a simulated sleep and stop signal.
        fast = script.replace("sleep 0.5", "if [ \"$count\" = 28 ]; then : > \"$file.stop\"; fi")
        subprocess.run(["sh","-c",fast,"sampler","capture","short.csv","30"],
                       cwd=self.folder,check=True)
        stages = [line.split(",")[-1] for line in
                  (self.folder/"short.csv").read_text().splitlines()[1:]]
        self.assertEqual(stages,["1"]*2+["2"]*12+["3"])
        long_run = fast.replace('= 28 ]', '= 3598 ]')
        subprocess.run(["sh","-c",long_run,"sampler","capture","long.csv","3600"],
                       cwd=self.folder, check=True)
        result = subprocess.run(["sh","-c",long_run,"sampler","capture","bad.csv","3601"],
                                cwd=self.folder, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"3600", result.stderr)
        # Exercise both transfer limits without a half-hour sampling loop.
        header, sample = output.splitlines()[:2]
        body = b"".join(str(i).zfill(80).encode()+b","+sample.split(b",",1)[1]+b"\n"
                        for i in range(3600))
        data = header+b"\n"+body
        self.assertGreater(len(data), transfer.LIMIT)
        (self.folder/"full.csv").write_bytes(data)
        capture = self.folder/"full.capture"
        capture.write_bytes(subprocess.check_output(["sh","-c",transfer.EXPORT,"export","full.csv"],
                                                    cwd=self.folder))
        with self.assertRaises(ValueError):
            transfer.unpack(capture.read_bytes())
        transfer.restore(capture, self.folder/"raw/full.csv")
        self.assertEqual(data, (self.folder/"raw/full.csv").read_bytes())
        with self.assertRaisesRegex(ValueError, "sample count"):
            transfer.resources(data+b"3600,"+sample.split(b",",1)[1]+b"\n")
        capped = script.replace("sleep 0.5", ":")
        result = subprocess.run(["sh","-c",capped,"sampler","capture","cap.csv","30"],
                                cwd=self.folder)
        self.assertEqual(result.returncode,2)
        (self.folder/"cg/cgroup.procs").write_text("21\n")
        output = subprocess.check_output(["sh","-c",script,"sampler","preflight"],cwd=self.folder)
        sample = transfer.resources(b"\n".join(output.splitlines()[:2]))[0]
        self.assertEqual(sample["scope_verified"],0)
        self.assertIsNone(sample["container_bytes"])

    def test_alignment_and_cost(self):
        batch = [dict(timestamp="2026-01-01T00:00:06+00:00", planned=1, status="completed",
                      gateway_elapsed_ms=2000,total_latency_ms=2000,completion_tokens=4,
                      phase="steady",case="test",run_id="mock",experiment="pilot",
                      profile="0.5b",location="gateway")]
        samples = []
        for i in range(31):
            cpu = min(4,max(i-12,0))*500000
            rate = 100 if 12 < i <= 16 else 0
            samples.append(dict(unix_ns=1767225600000000000+i*500000000, uptime_s=i/2,
                                elapsed_s=i/2, process_cpu_pct=rate,cpu_pct=rate,
                                usage_usec=cpu,process_usec=cpu,pid=1,start_ticks=50,
                                scope_verified=1,stage=3 if i==30 else 2 if i>=18 else 1))
        self.assertEqual(window(samples,batch,False)["coverage"],"unverified_clock")
        summary = window(samples,batch,True)
        self.assertEqual(summary["coverage"],"complete")
        self.assertEqual(summary["process_idle_cpu_pct"],0)
        self.assertEqual(summary["process_steady_cpu_pct"],100)
        self.assertEqual(summary["process_steady_peak_pct"],100)
        self.assertEqual(summary["process_cpu_s_per_request"],2)
        self.assertEqual(summary["process_cpu_ms_per_generated_token"],500)
        self.assertEqual(window(samples[:-1],batch,True)["coverage"],"incomplete_no_end_marker")
        self.assertEqual(window(samples[4:],batch,True)["coverage"],"incomplete_margins")
        samples[20]["unix_ns"] += 200000000
        self.assertEqual(window(samples,batch,True)["coverage"],"clock_discontinuity")

    async def test_timeout(self):
        def timeout(_):
            raise httpx.ReadTimeout("fixture")
        rows = await self.block(timeout)
        self.assertEqual([x["error"] for x in rows],["timeout"]*2)

    async def test_incomplete(self):
        rows = await self.block(lambda rid: fixture(r.TASKS["turkey"],rid).split(b"event: metrics")[0])
        self.assertEqual([x["error"] for x in rows],["incomplete_stream"]*2)

    async def test_budget_before_io(self):
        with self.assertRaises(ValueError):
            await self.block(lambda rid: 200, budget=6)
        self.assertFalse(self.file.exists())
        self.assertFalse(self.calls)

    def test_schedule_and_quality(self):
        for phase, n in zip(r.PHASES,[5,20,15,10,24]):
            plan = r.schedule(phase)
            self.assertEqual(sum(s=="steady" for s,_ in plan), n)
            self.assertLessEqual(len(plan),25)
            for _, name in plan:
                t=r.TASKS[name]
                self.assertLessEqual(t["tokens"]+Generation(**t["body"]).max_tokens,1024)
        self.assertTrue(r.quality(r.TASKS["missing-rul"],"Unknown."))
        self.assertFalse(r.quality(r.TASKS["missing-rul"],"24"))
        self.assertTrue(r.quality(r.TASKS["zero"],"0.0"))
        self.assertTrue(r.quality(r.TASKS["medium"],"42.5"))
        with self.assertRaises(ValueError):
            r.schedule("industrial",2)

    def test_paste_export_import_report(self):
        # Run the actual shell bootstrap without a repository or a credential.
        env = dict(PATH=os.environ["PATH"], TMPDIR=str(self.folder), HOME=str(self.folder))
        def shell(cmd):
            return subprocess.check_output(["sh","-ec",cmd],cwd=self.folder,env=env)
        for kind in ("sampler","client"):
            out = shell(transfer.bundle(kind)+"\npwd")
            root = Path(out.decode().splitlines()[-1])
            if kind=="client":
                shell(f'cd "{root}" && "{sys.executable}" -B remote.py --help')
            else:
                shell(f'sh -n "{root}/resources.sh"')
        header = (transfer.ROOT/"benchmarks/llm/resources.sh").read_text().split("header=")[1].splitlines()[0]
        sample = header+"\n1,1000,0,0,120,max,140,0,0,0,,0\n1.5,251000,1,2,121,max,140,0,0,0,,200000\n"
        sampler = self.folder/"test.csv"
        sampler.write_text(sample)
        rows = asyncio.run(self.block(lambda rid: fixture(r.TASKS["turkey"],rid)))
        for file in (self.file,sampler):
            capture = self.folder/"capture"
            data = shell(f'sh "{root}/export.sh" "{file.name}"')
            capture.write_bytes(data)
            transfer.restore(capture,self.folder/"raw"/file.name)
            with self.assertRaises(ValueError):
                transfer.unpack(data.replace(data.split()[1],b"f"*64))
        samples = transfer.resources(sampler.read_bytes())
        self.assertEqual(samples[1]["cpu_pct"],50)
        self.assertEqual(samples[1]["process_cpu_pct"],40)
        self.assertIsNone(samples[1]["rss_bytes"])
        self.assertEqual(len(rows),7)
        render_remote(self.folder)
        for f in ("test-resources.png","performance.png","report.md","comparison.csv","validation.json"):
            self.assertTrue((self.folder/f).is_file())
