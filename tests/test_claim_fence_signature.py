"""A leading UTF-8 signature must not swap code and prose in claim review."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/scan_claims.py"


class ClaimFenceSignatureTests(unittest.TestCase):
    def test_opening_fences_keep_examples_out_and_real_claims_in(self):
        for encoding in ("utf-8", "utf-8-sig"):
            for prefix, fence in (("", "```"), ("", "~~~"), ("> ", "```")):
                with self.subTest(encoding=encoding, prefix=prefix, fence=fence):
                    with tempfile.TemporaryDirectory() as tmp:
                        report = Path(tmp) / "review.md"
                        report.write_text(
                            f"{prefix}{fence}text\n{prefix}更快 [E5]\n{prefix}{fence}\n"
                            f"{prefix}导出更好 [E2]\n",
                            encoding=encoding,
                        )
                        result = subprocess.run(
                            [sys.executable, str(SCRIPT), tmp],
                            capture_output=True, encoding="utf-8",
                        )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout.splitlines(), [
                        f"review.md:4\t[[E2]]\t{prefix}导出更好 [E2]"
                    ])
                    self.assertIn("1 条强结论", result.stderr)
