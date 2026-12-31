"""Rerunning the generator must not report retired on-disk cases as a clean suite."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "evals" / "build_cases.py"


class CaseDiscoveryTests(unittest.TestCase):
    def test_retired_case_blocks_before_any_active_case_is_rewritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            script = base / SOURCE.name
            shutil.copyfile(SOURCE, script)
            # Represent a prior version that shipped one additional case.
            subprocess.run([sys.executable, "-c", "import build_cases as b; "
                            "b.CASES['retired-smoke'] = b.CASES['smoke']; b.main()"],
                           cwd=base, check=True, capture_output=True)
            cases = base / "cases"
            active = cases / "smoke" / "prompt.md"
            active.write_bytes(b"keep active bytes until preflight succeeds")
            retired = cases / "retired-smoke"
            retired_prompt = (retired / "prompt.md").read_bytes()

            result = subprocess.run([sys.executable, str(script)], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, b"")
            self.assertIn(b"retired-smoke", result.stderr)
            self.assertEqual(active.read_bytes(), b"keep active bytes until preflight succeeds")
            self.assertEqual((retired / "prompt.md").read_bytes(), retired_prompt)

            retired.rename(base / "saved-retired-case")
            notes = cases / "notes"
            notes.mkdir()
            (notes / "notes.txt").write_bytes(b"synthetic note")
            subprocess.run([sys.executable, str(script)], check=True, capture_output=True)
            self.assertIn(b"name: smoke", active.read_bytes())
            self.assertEqual((base / "saved-retired-case" / "prompt.md").read_bytes(), retired_prompt)
            self.assertEqual((notes / "notes.txt").read_bytes(), b"synthetic note")
