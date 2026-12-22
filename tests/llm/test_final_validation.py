"""Only mock HTTP, synthetic counters and temporary render targets."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import httpx

from benchmarks.llm import relaxed, remote as r, transfer
from benchmarks.llm.publication import final
from llm.gateway import client
from llm.gateway.config import PROFILES, Settings
from llm.gateway.prompts import identity
from llm.gateway.schema import Generation
from tests.llm.test_industrial import capture


class Configuration(unittest.IsolatedAsyncioTestCase):
    def test_manifests(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("Manifest validation needs PyYAML in the local test environment")

        def load(stem):
            path = Path("rul-deployment", stem+".yaml")
            if not path.exists():
                path = path.parent / "experiments" / path.name
            return yaml.safe_load(path.read_text())

        runtime = load("llama-3b-final")
        self.assertEqual(runtime, load("llama-3b-relaxed"))
        model = load("qwen25-3b-q4km")["spec"]
        self.assertEqual((model["revision"], model["files"]), (PROFILES["3b"].revision, [PROFILES["3b"].filename]))
        gateway = load("llm-gateway-3b-final")
        old = load("llm-gateway-3b-grounded")
        for setting in old["spec"]["container"]["env"]:
            if setting["key"] == "LLM_CACHE_PROMPT":
                setting["value"] = "true"
            if setting["key"] == "LLM_PROMPT_PROFILE":
                setting["value"] = "generic"
        self.assertEqual(gateway, old)
        env = {e["key"]: e["value"] for e in gateway["spec"]["container"]["env"] if "value" in e}
        with patch.dict(os.environ, env, clear=True):
            cfg = Settings.from_env()
        self.assertEqual(cfg.prompt_profile, "generic")
        self.assertEqual(cfg.sha256, PROFILES["3b"].sha256)
        self.assertTrue(r.runtime(r.FINAL).items() <= cfg.metadata().items())
        self.assertTrue(cfg.cache_prompt)

    async def test_completion_override(self):
        def handler(request):
            params = json.loads(request.content)
            self.assertIs(params["cache_prompt"], True)
            self.assertEqual(params["prompt"], [10, 11])
            self.assertEqual(params["n_predict"], 256)
            return httpx.Response(200, text='data: {"stop":true}\n\n')
        async with httpx.AsyncClient(base_url="http://mock.invalid", transport=httpx.MockTransport(handler)) as http:
            frames = [f async for f in client.generate(http, Generation(prompt="Test", max_tokens=256), [10,11], True)]
        self.assertEqual(frames, [{"stop": True}])

    def test_cache_evidence(self):
        event = dict(runtime_build="b11429-d81235049", hardware="lab-test", cache_prompt=True,
                     cached_tokens=492, prefill_tokens=20, prompt_tokens=512, completion_tokens=3,
                     observed_stream_tokens=3, prefill_rate_source="runtime", decode_rate_source="runtime",
                     prefill_ms=400, prefill_tokens_per_second=50, decode_ms=100, decode_tokens_per_second=20)
        r.check_cache(event)
        for key, bad in (("cached_tokens", None), ("cached_tokens", -1), ("prefill_tokens", 512),
                         ("cache_prompt", False), ("prefill_tokens_per_second", 1280), ("decode_ms", None)):
            with self.assertRaises(r.Failure):
                r.check_cache(dict(event, **{key: bad}))
        with self.assertRaises(r.Failure):
            r.check_prompt({}, r.FINAL)
        with self.assertRaises(ValueError):
            r.check_final("7b", "dashboard", 25, 3, 300)

    def test_no_partial_publication(self):
        rows = [dict(experiment=r.FINAL, status="completed", cached_tokens=0)]*25
        with self.assertRaisesRegex(ValueError, "coverage"):
            final.summary(rows, {"coverage":"unverified_clock"})
        with self.assertRaisesRegex(ValueError, "No runtime evidence"):
            final.summary(rows, {"coverage":"complete","scope_verified":True})


def sample_bytes():
    header = ("uptime_s usage_usec nr_throttled throttled_usec container_bytes limit_bytes "
              "lifetime_peak_bytes oom oom_kill swap_bytes rss_bytes process_usec unix_ns pid "
              "start_ticks clock_ticks_hz scope_verified rss_anon_kib rss_file_kib rss_shmem_kib "
              "cgroup_anon_bytes cgroup_file_bytes stage").replace(" ", ",")
    lines = [header]
    for i in range(283):
        stage = 3 if i == 282 else 2 if i >= 270 else 1
        fields = [i/2, i*500000, 0, 0, 2**30, "max", 2**30, 0, 0, 0, 2**31, i*500000,
                  1767225600000000000+i*500000000, 1, 45, 100, 1, 10, 20, 0, 1, 2, stage]
        lines.append(",".join(map(str, fields)))
    return ("\n".join(lines)+"\n").encode()


@unittest.skipUnless((relaxed.FOLDER / "industrial-v2.json").exists(), "Needs frozen archive")
class FinalBlock(unittest.IsolatedAsyncioTestCase):
    async def test_mock_run_retrieval_review_and_figures(self):
        tasks = r.workload(r.FINAL, relaxed.FOLDER)
        self.assertEqual(r.digest(tasks), r.RELAXED_SHA)
        self.assertEqual(tasks, r.workload(r.RELAXED, relaxed.FOLDER))
        plan = r.schedule(r.FINAL, tasks=tasks)
        self.assertEqual(plan, [("warmup","turkey")] + [("steady", k) for k in sorted(tasks)])
        with self.assertRaises(ValueError):
            r.schedule(r.FINAL, warmups=0, tasks=tasks)
        bodies = []

        def respond(req):
            i = len(bodies)
            task = r.scheduled_task(tasks, r.FINAL, plan[i][1])
            body = json.loads(req.content)
            self.assertEqual(body, task["body"])
            bodies.append(r.digest(body))
            n = task["tokens"]
            cached = 0 if i < 2 else 20
            meta = dict(request_id="unit-"+str(i), model=r.PROFILES["3b"]["model"],
                        supplied_context=body.get("context"), output="model_generated", **identity("generic"))
            event = dict(r.PROFILES["3b"], **r.runtime(r.FINAL), **Generation(**body).parameters(),
                         **identity("generic"), request_id=meta["request_id"], status="completed",
                         hardware="lab-test", runtime_build="b11429-d81235049", tokenized_prompt_tokens=n,
                         prompt_tokens=n, cached_tokens=cached, prefill_tokens=n-cached, completion_tokens=3,
                         observed_stream_tokens=3, prefill_rate_source="runtime", decode_rate_source="runtime",
                         ttft_ms=1000, total_latency_ms=2000, gateway_elapsed_ms=2010,
                         prefill_ms=1000, prefill_tokens_per_second=n-cached, decode_ms=1000,
                         decode_tokens_per_second=2, stop_type="eos",
                         timestamp=datetime.fromtimestamp(1767225606+5*i, timezone.utc).isoformat())
            stream = "".join(f"event: {k}\ndata: {json.dumps(v)}\n\n" for k,v in
                             [("metadata",meta), ("generated",{"text":"mock answer"}), ("metrics",event)])
            return httpx.Response(200, text=stream, headers={"content-type":"text/event-stream"})

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            raw = folder / "raw"
            out = folder / "outputs"
            final.prepare(folder, out)
            raw.mkdir()
            async with httpx.AsyncClient(base_url="http://mock.invalid", transport=httpx.MockTransport(respond)) as http:
                with patch.object(r,"HERE",folder), patch("asyncio.sleep"):
                    ok = await r.run(http, folder/"test.jsonl", r.FINAL, "dashboard", "3b", timeout=300)
            self.assertTrue(ok)
            self.assertEqual(len(set(bodies)),25)
            for kind, ext, data in [("client","jsonl",(folder/"test.jsonl").read_bytes()),
                                   ("sampler","csv",sample_bytes())]:
                path = folder / f"final3b-{kind}.capture"
                path.write_bytes(capture(data))
                transfer.restore(path, raw / ("final3b."+ext))
            with self.assertRaisesRegex(ValueError,"validation.json"):
                final.analyze(folder, False)
            s, review = final.analyze(folder, True)
            self.assertEqual((s["reused"], s["no_reuse"], s["cached_tokens"]), (23,1,460))
            self.assertEqual(s["active_cpu_pct"], 100)
            self.assertEqual(s["rss_mib"], 2048)
            self.assertEqual(len(review), 9)
            self.assertTrue(all(e["answer"] == "mock answer" for e in review))
            path = folder / "semantic.json"
            path.write_text("{}")
            with self.assertRaises(ValueError):
                final.grades(review, path)
            path.write_text(json.dumps({e["request_id"]:dict(grade="Review",reason="unit test") for e in review}))
            final.publish(s, final.grades(review, path), out)
            for ext in ("pdf","svg","png"):
                self.assertEqual(len(list(out.rglob("*."+ext))), 3)
