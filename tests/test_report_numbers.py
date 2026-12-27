"""Offline reports must not embed number tokens that break the viewer's JSON.parse."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


class ReportNumberTests(unittest.TestCase):
    def render(self, root, token):
        config = ('{"samples":[{"id":"s","title":"NaN","input":{"src":"clip.png"},'
                  '"rank":{"A":' + token + '}}]}')
        (root / "report.json").write_text(config, encoding="utf-8")
        (root / "clip.png").write_bytes(b"fixture")
        return subprocess.run([sys.executable, str(SCRIPT), str(root), "--copy-media"],
                              capture_output=True, text=True)

    def test_unrepresentable_numbers_preserve_existing_report(self):
        for token in ("NaN", "Infinity", "-Infinity", "1e400", "-1e400"):
            with self.subTest(token=token), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                out = root / "report.html"
                out.write_bytes(b"last good report")
                result = self.render(root, token)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("report.json", result.stderr)
                self.assertIn("must be finite", result.stderr)
                self.assertIn(token, result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertEqual(out.read_bytes(), b"last good report")
                self.assertFalse((root / "report_assets").exists())

    def test_finite_numbers_and_literal_strings_round_trip(self):
        for token, expected in (("0", 0), ("-1.25e2", -125.0), ("1e308", 1e308)):
            with self.subTest(token=token), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                result = self.render(root, token)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["samples"], 1)
                page = (root / "report.html").read_text(encoding="utf-8")
                payload = re.search(r'<script type="application/json" id="data">(.*?)</script>', page, re.S)
                sample = json.loads(payload[1], parse_constant=self.fail)["samples"][0]
                self.assertEqual(sample["rank"]["A"], expected)
                self.assertEqual(sample["title"], "NaN")
                self.assertEqual((root / sample["input"]["src"]).read_bytes(), b"fixture")
