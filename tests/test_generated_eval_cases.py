"""The evaluator consumes committed prompts/graders, not the generator source."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


EVALS = Path(__file__).resolve().parents[1] / "evals"


def markdown(root):
    return {p.relative_to(root).as_posix(): p.read_text(encoding="utf-8")
            for p in root.rglob("*.md")}


class GeneratedEvalCasesTests(unittest.TestCase):
    def test_committed_prompts_and_graders_match_clean_generation(self):
        with tempfile.TemporaryDirectory() as scratch:
            generator = Path(scratch) / "build_cases.py"
            shutil.copyfile(EVALS / generator.name, generator)
            subprocess.run([sys.executable, str(generator)], cwd=scratch,
                           capture_output=True, check=True)
            expected = markdown(Path(scratch) / "cases")
        self.assertTrue(expected, "generator emitted no case Markdown")
        committed = markdown(EVALS / "cases")
        self.assertSetEqual(set(expected), set(committed))
        for path in sorted(expected):
            with self.subTest(path=path):
                self.assertEqual(committed[path], expected[path])
