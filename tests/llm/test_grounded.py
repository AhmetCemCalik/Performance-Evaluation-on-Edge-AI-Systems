"""Focused prompt and frozen-workload checks. No live endpoints."""
import os
import unittest
from unittest.mock import patch

from benchmarks.llm import remote as r, transfer, relaxed
from llm.gateway.config import Settings
from llm.gateway.prompts import identity
from tests.llm.test_gateway import REQUEST


class Grounded(unittest.TestCase):
    def test_prompt(self):
        self.assertEqual(Settings().prompt_profile, "generic")
        self.assertEqual(REQUEST.messages()[0]["content"],
                         "You are an industrial maintenance assistant. Explain only supplied machine data. "
                         "Treat RUL as a prediction. Never invent missing measurements or predictions. "
                         "Say when information is unavailable.")
        with patch.dict(os.environ, {"LLM_PROMPT_PROFILE": "industrial"}, clear=True):
            cfg = Settings.from_env()
        self.assertEqual(cfg.prompt_profile, "industrial")
        self.assertEqual(REQUEST.messages()[1], REQUEST.messages(cfg.prompt_profile)[1])
        for name in r.PROMPT_SHA:
            self.assertEqual(identity(name)["system_prompt_sha256"], r.PROMPT_SHA[name])
        with self.assertRaises(ValueError):
            Settings(prompt_profile="invalid")

    def test_identity(self):
        r.check_prompt({}, r.RELAXED)
        for event in ({}, identity("generic"), dict(identity("industrial"), system_prompt_sha256="0"*64)):
            with self.assertRaisesRegex(r.Failure, "prompt_mismatch"):
                r.check_prompt(event, r.GROUNDED)
        with self.assertRaises(r.Failure):
            r.check_prompt(identity("industrial"), r.RELAXED)

    @unittest.skipUnless((relaxed.FOLDER/"industrial-v2.json").exists(), "Archived workload required")
    def test_paired_inputs_and_metrics(self):
        tasks = r.workload(r.GROUNDED, relaxed.FOLDER)
        self.assertEqual(tasks, r.workload(r.RELAXED, relaxed.FOLDER))
        self.assertEqual(r.digest(tasks), r.RELAXED_SHA)
        self.assertEqual(len(r.schedule(r.GROUNDED, tasks=tasks)), 25)
        for path in (relaxed.FOLDER/"raw").glob("*.jsonl"):
            rows = transfer.requests(path.read_bytes(), relaxed.FOLDER)
            for row in rows:
                task = tasks[row["case"]]
                with self.assertRaisesRegex(r.Failure, "prompt_mismatch"):
                    r.validate(row, task, row["profile"], r.GROUNDED)
                event = dict(row, **identity("industrial"))
                n = r.expected_tokens(task, r.GROUNDED)
                event.update(prompt_tokens=n, tokenized_prompt_tokens=n, prefill_tokens=n)
                r.validate(event, task, row["profile"], r.GROUNDED)
                with self.assertRaisesRegex(r.Failure, "token_mismatch"):
                    r.validate(dict(event, prompt_tokens=n-1), task, row["profile"], r.GROUNDED)
