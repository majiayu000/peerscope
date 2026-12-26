"""Exercise repeated measurement identities through the offline benchmark CLI."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/bench_summary.py"
BASE = {"scenario": "query", "product": "base", "version": "1", "load": "1KB",
        "concurrency": 1, "samples_ms": [10]}


class BenchmarkRoundTests(unittest.TestCase):
    def summarize(self, *overrides):
        with tempfile.TemporaryDirectory() as workspace:
            raw = Path(workspace)
            for index, changes in enumerate(overrides):
                target = raw / f"{index:02d}.json"
                target.write_text(json.dumps(BASE | changes), encoding="utf-8")
            return subprocess.run([sys.executable, str(SCRIPT), str(raw)],
                                  capture_output=True, text=True)

    def test_reject_copied_or_conflicting_explicit_round(self):
        for number, samples in [(1, [10]), ("1", [300]), ("baseline-A", [10])]:
            with self.subTest(number=number, samples=samples):
                first = 1 if number == "1" else number
                out = self.summarize({"round": first}, {"round": number, "samples_ms": samples})
                self.assertEqual(out.returncode, 1, out.stdout)
                self.assertEqual(out.stdout, "")
                self.assertIn("duplicate benchmark round", out.stderr)
                self.assertIn("00.json", out.stderr)
                self.assertIn("01.json", out.stderr)

    def test_independent_runs_remain_comparable(self):
        out = self.summarize({"round": 0}, {"round": 1, "samples_ms": [30]},
                             {"round": 0, "product": "peer"},
                             {"round": 0, "scenario": "batch"},
                             {"round": 0, "load": "2KB"},
                             {"round": 0, "concurrency": 2})
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(len(out.stdout.splitlines()), 7)
        self.assertIn("| query | 1KB | 1 | base | 1 | 2 | 20.00 |", out.stdout)

    def test_legacy_unidentified_records_still_pool(self):
        out = self.summarize({}, {}, {"round": 1})
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("| base | 1 | 3 | 10.00 |", out.stdout)

    def test_invalid_explicit_identifiers_do_not_form_rounds(self):
        for value in (None, True, [], {}, 1.5, "  "):
            with self.subTest(value=value):
                out = self.summarize({"round": value})
                self.assertEqual(out.returncode, 1)
                self.assertEqual(out.stdout, "")
                self.assertIn("00.json: round must be an integer or a nonblank string", out.stderr)


if __name__ == "__main__":
    unittest.main()
