import csv
import json
import tempfile
import unittest
from pathlib import Path

from benchmarks.llm.benchmark import export, summarize


class Statistics(unittest.TestCase):
    def test_rates_and_percentiles(self):
        rows = [dict(status="completed", completion_tokens=2, total_latency_ms=n)
                for n in range(1, 21)]
        rows.extend([dict(status="failed"), dict(status="cancelled")])
        s = summarize(rows, 5)
        self.assertEqual(s["completed"], 20)
        self.assertEqual(s["failed"], 1)
        self.assertEqual(s["cancelled"], 1)
        self.assertEqual(s["total_latency_ms_median"], 10.5)
        self.assertEqual(s["total_latency_ms_p95"], 19)
        self.assertEqual(s["aggregate_tokens_per_second"], 8)
        self.assertIsNone(s["prefill_ms_median"])

    def test_no_success_export(self):
        rows = [dict(status="failed", error="timeout")]
        s = summarize(rows, 5)
        self.assertEqual(s["error_rate"], 1)
        s.update(experiment="A", quantization="test", target=128, max_tokens=32,
                 threads=2, context=2048, concurrency=1)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            export(path, rows, [s], dict(os="local", memory_bytes=1024, logical_cpus=1), [])
            self.assertEqual(json.loads((path / "summary.json").read_text()), [s])
            with (path / "requests.csv").open() as f:
                self.assertEqual(list(csv.DictReader(f)), rows)
