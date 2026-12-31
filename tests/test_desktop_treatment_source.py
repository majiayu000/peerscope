"""The Desktop eval treatment must be the selected checkout's committed skill."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


GUIDE = Path(__file__).resolve().parents[1] / "evals" / "DESKTOP.md"


class DesktopTreatmentTest(unittest.TestCase):
    def test_treatment_is_the_selected_revision_not_an_installed_or_dirty_copy(self):
        guide = GUIDE.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            repo, run = root / "source checkout", root / "eval run"
            skill = repo / "skills" / "peerscope"
            skill.mkdir(parents=True)
            run.mkdir()
            home = root / "home"
            installed = home / ".claude" / "skills" / "peerscope" / "SKILL.md"
            installed.parent.mkdir(parents=True)
            installed.write_text("stale install", encoding="utf-8")
            env = {**os.environ, "HOME": str(home), "PEERSCOPE_RUN": str(run),
                   "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=repo, env=env, text=True)

            git("init", "-q")
            (skill / "SKILL.md").write_text("selected revision", encoding="utf-8")
            (skill / "helper.txt").write_text("selected helper", encoding="utf-8")
            (repo / "grader.txt").write_text("private rubric", encoding="utf-8")
            git("add", ".")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "commit", "-qm", "fixture")
            rev = git("rev-parse", "HEAD").strip()
            (skill / "SKILL.md").write_text("dirty worktree", encoding="utf-8")
            recipe = re.search(r"^```sh\n(.*?)^```$", guide, re.M | re.S)
            self.assertIsNotNone(recipe, "no committed treatment preparation command")

            def prepare():
                return subprocess.run(["sh", "-c", recipe[1]], cwd=skill, env=env,
                                      capture_output=True, text=True)

            result = prepare()
            self.assertEqual(result.returncode, 0, result.stderr)
            entry = Path(result.stdout.strip())
            self.assertTrue(entry.is_absolute())
            self.assertTrue(entry.is_relative_to(run.resolve()))
            self.assertEqual(entry.read_text(encoding="utf-8"), "selected revision")
            self.assertEqual((entry.parent / "helper.txt").read_text(), "selected helper")
            self.assertFalse(list(run.rglob("grader.txt")))
            self.assertEqual((run / "treatment" / "commit.txt").read_text().strip(), rev)
            self.assertNotEqual(prepare().returncode, 0)  # Never clobber an earlier treatment.
            self.assertEqual(installed.read_text(encoding="utf-8"), "stale install")
