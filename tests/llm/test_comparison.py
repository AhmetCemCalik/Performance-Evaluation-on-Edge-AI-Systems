import os
import subprocess
import unittest
from unittest.mock import patch

from llm.gateway.config import PROFILES, Settings
from benchmarks.llm.compare import load_time, plan
from benchmarks.llm.report import stats


class Profiles(unittest.TestCase):
    def test_pins(self):
        self.assertEqual(set(PROFILES), {"0.5b", "3b"})
        self.assertEqual(Settings(), Settings.for_profile("0.5b"))
        for name, p in PROFILES.items():
            with patch.dict(os.environ, {"LLM_PROFILE": name, "LLM_CACHE_PROMPT": "true"}, clear=True):
                cfg = Settings.from_env()
            self.assertEqual(cfg.model, p.model)
            self.assertIn(p.sha256, cfg.alias)
            self.assertTrue(cfg.metadata()["cache_prompt"])
            self.assertTrue(p.path.name.endswith("-q4_k_m.gguf"))
            self.assertEqual(len(p.revision), 40)

    def test_conflicts(self):
        with self.assertRaises(ValueError):
            Settings.for_profile("unknown")
        with patch.dict(os.environ, {"LLM_PROFILE": "3b", "LLM_SHA256": PROFILES["0.5b"].sha256},
                        clear=True), self.assertRaises(ValueError):
            Settings.from_env()
        with self.assertRaises(ValueError):
            Settings(sha256=PROFILES["3b"].sha256)
        with self.assertRaises(ValueError):
            Settings(model=PROFILES["3b"].model, revision=PROFILES["3b"].revision)

    def test_launcher_rejects_bad_profile_without_start(self):
        result = subprocess.run(["sh", "llm/server.sh"],
                                env={"PATH": os.environ["PATH"], "LLM_PROFILE": "unknown",
                                     "LLM_MODEL_PATH": "/nonexistent"},
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unknown LLM_PROFILE", result.stderr)


class Comparison(unittest.TestCase):
    def test_controlled_sweeps(self):
        runs = list(plan())
        cases = [run.case for run in runs]
        self.assertEqual(sum(r.repeats for r in runs if r.case.experiment == "baseline"), 20)
        self.assertEqual({c.target for c in cases}, {128, 512, 1024, 2048})
        self.assertEqual({c.limit for c in cases}, {32, 128, 256})
        self.assertEqual({c.threads for c in cases}, {1, 2, 4, 8})
        self.assertEqual({c.context for c in cases}, {2048, 4096, 8192})
        self.assertEqual({c.concurrency for c in cases if c.slots == 4}, {1, 2, 4})
        self.assertTrue(all(c.target + c.limit <= c.context // c.slots for c in cases))
        self.assertEqual([r.reuse for r in runs if r.case.experiment.startswith("prefix")],
                         [False, True])
        self.assertTrue(all(r.case.threads <= 4 for r in plan(cpus=4)))

    def test_load_time(self):
        lines = ("0.00.098.127 I srv    load_model: loading model 'model.gguf'\n"
                 "0.01.237.313 I srv  llama_server: model loaded\n")
        self.assertAlmostEqual(load_time(lines), 1139.186)
        self.assertIsNone(load_time("no timestamps"))

    def test_shared_rss_and_wave_seconds(self):
        rows = []
        for wave in (0, 1):
            for lane in (0, 1):
                rows.append(dict(experiment="concurrent-2", phase="steady", launch=1,
                                 profile="3b", wave=wave, wave_s=2, lane=lane, wave_rss_samples=wave+1,
                                 wave_rss_mean_bytes=(1+wave*3)*2**20, wave_rss_peak_bytes=6*2**20,
                                 status="completed", completion_tokens=10, ttft_ms=wave+1))
        rows[-1].update(status="failed", error="timeout")
        s, = stats(rows)
        self.assertEqual(s["waves"], 2)
        self.assertEqual(s["avg_rss_mib"], 3)
        self.assertEqual(s["peak_rss_mib"], 6)
        self.assertEqual(s["timeout_rate"], .25)
        self.assertEqual(s["error_rate"], .25)
        self.assertEqual(s["aggregate_tokens_per_second"], 7.5)
        self.assertAlmostEqual(s["ttft_ms_sd"], 1 / (3 ** .5))
