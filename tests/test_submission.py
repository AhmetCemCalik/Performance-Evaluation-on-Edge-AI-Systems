"""Offline checks for the submitted evidence and the deployment templates."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from benchmarks.llm import transfer


class SubmissionTests(unittest.TestCase):
    def test_credentials_are_references(self):
        root = Path("rul-deployment")
        example = yaml.safe_load((root / "examples/rul-dashboard-secret.example.yaml").read_text())
        self.assertEqual(example["metadata"]["name"], "rul-dashboard-llm")
        self.assertTrue(example["data"] == {"api-key": "REPLACE_WITH_PRIVATE_GATEWAY_KEY"})
        for path in root.rglob("*.yaml"):
            with self.subTest(path=path):
                doc = yaml.safe_load(path.read_text())
                if doc["kind"] == "Secret":
                    self.assertEqual(path.parent, root / "examples")
                if path.name.startswith(("industrial-dashboard", "llm-gateway")):
                    env = doc["spec"]["container"]["env"]
                    entries = [item for item in env if item["key"] == "LLM_API_KEY"]
                    self.assertTrue(entries == [{"key": "LLM_API_KEY",
                                                 "valueFromSecret": "rul-dashboard-llm/api-key"}])

    def test_evidence_inventory(self):
        entries = (transfer.ROOT / "docs/evaluation/SHA256SUMS").read_text().splitlines()
        self.assertTrue(entries)
        for line in entries:
            expected, name = line.split("  ", 1)
            with self.subTest(path=name):
                data = (transfer.ROOT / name).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), expected)

    def test_archive_requires_exact_content_and_location(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(transfer, "ROOT", Path(tmp).resolve()):
            root = transfer.ROOT
            path = root / "block/raw/test.jsonl"
            path.parent.mkdir(parents=True)
            path.write_bytes(b"original")
            index = root / "docs/evaluation/SHA256SUMS"
            index.parent.mkdir(parents=True)
            index.write_text(hashlib.sha256(b"original").hexdigest() + "  block/raw/test.jsonl\n")
            self.assertEqual(transfer.verified_raw(path), b"original")
            other = path.with_name("other.jsonl")
            other.write_bytes(b"original")
            with self.assertRaises(ValueError):
                transfer.verified_raw(other)
            path.write_bytes(b"modified")
            with self.assertRaises(ValueError):
                transfer.verified_raw(path)
            path.write_bytes(b"original")
            (root / "block/test-client.capture").write_bytes(b"broken")
            with self.assertRaises(ValueError):
                transfer.verified_raw(path)
