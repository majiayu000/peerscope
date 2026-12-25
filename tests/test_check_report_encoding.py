"""CLI regression tests for lossless report input validation."""
import codecs
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/check_report.py"


class ReportEncodingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def check(self, *targets):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, targets)],
                              capture_output=True, text=True, encoding="utf-8")

    def test_invalid_utf8_is_not_a_clean_report(self):
        report = self.root / "00-README.md"
        report.write_bytes(b"# Findings\nResult: 2\xff5.\n")
        result = self.check(report)
        self.assertEqual(result.returncode, 1)
        self.assertIn("00-README.md", result.stderr)
        self.assertIn("UTF-8", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn("没有发现问题", result.stderr)

    def test_signature_does_not_make_invalid_payload_valid(self):
        report = self.root / "signed.md"
        report.write_bytes(codecs.BOM_UTF8 + b"# Findings\nResult:\xe2\x82")
        result = self.check(report)
        self.assertEqual(result.returncode, 1)
        self.assertIn("signed.md", result.stderr)
        self.assertIn("UTF-8", result.stderr)

    def test_round_checks_remaining_reports_after_bad_input(self):
        subdir = self.root / "reports"
        subdir.mkdir()
        (subdir / "a.md").write_bytes(b"bad\xff")
        (subdir / "b.md").write_text("HN 1234567\n", encoding="utf-8")
        result = self.check(self.root)
        self.assertEqual(result.returncode, 1)
        self.assertIn(str(Path("reports/a.md")), result.stderr)
        self.assertIn(str(Path("reports/b.md")) + ":1", result.stdout)

    def test_valid_utf8_with_and_without_signature_still_passes(self):
        report = self.root / "round.md"
        for signature in (b"", codecs.BOM_UTF8):
            with self.subTest(signature=signature):
                report.write_bytes(signature + "# 结论\n样本量：42。\n".encode("utf-8"))
                result = self.check(report)
                self.assertEqual(result.returncode, 0, result.stderr)
