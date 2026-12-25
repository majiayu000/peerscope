"""The resume CLI reports confirmed only for a boolean backed by user attribution."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/init_workspace.py"
ROUND = "20261225-s2"


def resume(root, premise):
    state = root / "state.json"
    record = {"name": "demo", "premise": premise, "rounds": [], "peers": [],
              "future_field": {"keep": True}}
    before = json.dumps(record).encode("utf-8")
    state.write_bytes(before)
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(root), "--stage", "2", "--name", "demo",
         "--date", "20261225"], capture_output=True, encoding="utf-8",
    )
    return state, before, result


class TestSavedPremise(unittest.TestCase):
    def test_invalid_or_unattributed_confirmation_is_rejected_before_writes(self):
        for premise, field in [
            ({"confirmed": "false", "confirmed_by": "assumed"}, "premise.confirmed"),
            ({"confirmed": 1, "confirmed_by": "user"}, "premise.confirmed"),
            ({"confirmed": None}, "premise.confirmed"),
            ({"confirmed": True, "confirmed_by": "assumed"}, "premise.confirmed_by"),
            ({"confirmed": True, "confirmed_by": ""}, "premise.confirmed_by"),
            ({"confirmed": True}, "premise.confirmed_by"),
        ]:
            with self.subTest(premise=premise), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                state, before, result = resume(root, premise)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertIn("state.json", result.stderr)
                self.assertIn(field, result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual(state.read_bytes(), before)
                self.assertEqual(list(root.iterdir()), [state])

    def test_valid_or_undecided_premises_preserve_resume_behavior(self):
        for premise, confirmed in [
            ({}, False),
            ({"confirmed": False}, False),
            ({"confirmed": False, "confirmed_by": ""}, False),
            ({"confirmed": False, "confirmed_by": "assumed"}, False),
            ({"confirmed": True, "confirmed_by": "user"}, True),
        ]:
            with self.subTest(premise=premise), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                state, _, result = resume(root, premise)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIs(json.loads(result.stdout)["premise_confirmed"], confirmed)
                self.assertTrue((root / "rounds" / ROUND / "00-README.md").is_file())
                saved = json.loads(state.read_text(encoding="utf-8"))
                self.assertEqual(saved["premise"], premise)
                self.assertEqual(saved["future_field"], {"keep": True})
