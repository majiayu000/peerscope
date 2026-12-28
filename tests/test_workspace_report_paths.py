"""Workspace initialization requires selected Markdown outputs to be files."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/init_workspace.py"


def invoke(root, stage, *options):
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(root), "--stage", stage, "--name", "demo",
         "--date", "20261224", *options], capture_output=True, text=True,
    )


class WorkspaceReportPaths(unittest.TestCase):
    def test_directory_is_not_an_existing_report(self):
        for stage, options, blocked in (
            ("2", ("--tier", "quick"), "00-README.md"),
            ("2", ("--plan",), "00-README.md"),
            ("2", (), "01-competitor-research.md"),
            ("2", (), "02-my-plan.md"),
            ("2", ("--tier", "deep"), "03-catchup-ledger.md"),
            ("G", (), "04-growth.md"),
        ):
            with self.subTest(stage=stage, options=options, blocked=blocked), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                state = root / "state.json"
                old = b'{"name":"demo","rounds":[],"premise":{},"peers":[]}'
                state.write_bytes(old)
                rdir = root / "rounds" / f"20261224-s{stage}"
                (rdir / blocked).mkdir(parents=True)
                result = invoke(root, stage, *options)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertIn(blocked, result.stderr)
                self.assertIn("expected a report file", result.stderr)
                self.assertEqual(state.read_bytes(), old)
                self.assertEqual(list(rdir.iterdir()), [rdir / blocked])
                self.assertFalse((root / "competitors").exists())

    def test_plan_preserves_existing_notes_and_ignores_unselected_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rdir = root / "rounds" / "20261224-s2"
            (rdir / "01-competitor-research.md").mkdir(parents=True)
            (rdir / "00-README.md").write_text("kept", encoding="utf-8")
            result = invoke(root, "2", "--plan")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((rdir / "00-README.md").read_text(encoding="utf-8"), "kept")
            self.assertTrue((rdir / "01-competitor-research.md").is_dir())
            state = json.loads((root / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["rounds"], ["20261224-s2"])


if __name__ == "__main__":
    unittest.main()
