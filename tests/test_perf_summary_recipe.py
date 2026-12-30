"""Run the published performance summary recipe against a disposable round."""
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import unittest


SKILL = Path(__file__).resolve().parents[1] / "skills" / "peerscope"
DOC = SKILL / "references" / "eval-performance.md"


class SummaryRecipeTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name)
        self.raw = self.cwd / "eval/perf/raw"
        self.raw.mkdir(parents=True)
        self.report = self.raw.parent / "SUMMARY.md"
        self.record = self.raw / "round.json"
        self.record.write_text(json.dumps({"product": "A B", "scenario": "batch",
                                          "load": "small", "concurrency": 1,
                                          "samples_ms": [10, 20]}), encoding="utf-8")
        self.env = dict(os.environ, PEERSCOPE_SKILL=str(SKILL), BASELINE_PRODUCT="A B")
        blocks = re.findall(r"```sh\n(.*?)\n *```", DOC.read_text(encoding="utf-8"), re.S)
        self.recipe, = [block for block in blocks if "bench_summary.py" in block]

    def run_recipe(self):
        return subprocess.run(["sh", "-c", self.recipe], cwd=self.cwd, env=self.env,
                              capture_output=True)

    def test_valid_run_replaces_report_with_complete_cli_output(self):
        self.report.write_bytes(b"old\n")
        direct = subprocess.run(["python3", str(SKILL / "scripts/bench_summary.py"),
                                 str(self.raw), "--baseline", "A B"], check=True,
                                capture_output=True)
        result = self.run_recipe()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.report.read_bytes(), direct.stdout)
        self.assertIn(b"15.00", direct.stdout)
        self.assertFalse(list(self.raw.parent.glob("SUMMARY.md.*")))

    def test_rejected_record_preserves_previous_report(self):
        self.report.write_bytes(b"prior report\n")
        self.record.write_bytes(b"{")
        result = self.run_recipe()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"round.json", result.stderr)
        self.assertEqual(self.report.read_bytes(), b"prior report\n")
        self.assertFalse(list(self.raw.parent.glob("SUMMARY.md.*")))

    def test_missing_baseline_does_not_create_report(self):
        self.env["BASELINE_PRODUCT"] = "unknown"
        result = self.run_recipe()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"unknown baseline", result.stderr)
        self.assertFalse(self.report.exists())
        self.assertFalse(list(self.raw.parent.glob("SUMMARY.md.*")))
