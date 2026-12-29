import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class BuildCasesEncodingTests(unittest.TestCase):
    def test_generator_uses_utf8_even_under_ascii_locale(self):
        source = Path(__file__).resolve().parents[1] / "evals" / "build_cases.py"
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            script = folder / source.name
            shutil.copyfile(source, script)
            env = dict(os.environ, LC_ALL="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0")
            ascii_run = subprocess.run([sys.executable, str(script)], env=env, capture_output=True)
            self.assertEqual(ascii_run.returncode, 0, ascii_run.stderr.decode("utf-8"))
            cases = folder / "cases"
            actual = {p.relative_to(cases): p.read_bytes() for p in cases.rglob("*.md")}
            env["PYTHONUTF8"] = "1"
            utf8_run = subprocess.run([sys.executable, str(script)], env=env, capture_output=True)
            self.assertEqual(utf8_run.returncode, 0, utf8_run.stderr.decode("utf-8"))
            expected = {p.relative_to(cases): p.read_bytes() for p in cases.rglob("*.md")}
            self.assertEqual(actual, expected)
            self.assertIn("我想做".encode(), actual[Path("process-stage0-whiteboard/prompt.md")])

    def test_unicode_checkout_receipt_under_strict_ascii(self):
        source = Path(__file__).resolve().parents[1] / "evals" / "build_cases.py"
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / "示例"
            folder.mkdir()
            script = folder / "build_cases.py"
            shutil.copyfile(source, script)
            env = dict(os.environ, PYTHONUTF8="1")
            def generate(encoding):
                return subprocess.run([sys.executable, str(script)],
                                      env=dict(env, PYTHONIOENCODING=encoding), capture_output=True)
            control = generate("utf-8:strict")
            self.assertEqual(control.returncode, 0, control.stderr)
            cases = folder / "cases"
            before = {p.relative_to(cases): p.read_bytes() for p in cases.rglob("*.md")}
            self.assertTrue(before)
            result = generate("ascii:strict")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, control.stdout.decode("utf-8").encode("ascii", "backslashreplace"))
            self.assertEqual(before, {p.relative_to(cases): p.read_bytes() for p in cases.rglob("*.md")})
