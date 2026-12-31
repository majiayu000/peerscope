"""Check the workspace requested by the skill-creator whiteboard fixture."""
import json
from pathlib import Path, PurePosixPath
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class WhiteboardWorkspaceTest(unittest.TestCase):
    def test_workspace_stays_inside_each_arm_and_iteration(self):
        cases = json.loads((ROOT / "evals/evals.json").read_text(encoding="utf-8"))["evals"]
        prompt = next(c["prompt"] for c in cases if c["name"] == "stage0-whiteboard-idea")
        destination = re.search(r"工作区放在\s*`?([^`。]+)`?。", prompt).group(1)
        # Bind the documented destination against different runner-assigned outputs
        # under one synthetic HOME. No model, actual user home, or network needed.
        roots = []
        for iteration in (1, 2):
            for arm in ("with_skill", "without_skill"):
                out = PurePosixPath("/eval") / str(iteration) / arm / "outputs"
                actual = PurePosixPath(destination.replace("<output-dir>", str(out)))
                if actual.parts[:1] == ("~",):
                    actual = PurePosixPath("/shared-home", *actual.parts[1:])
                with self.subTest(iteration=iteration, arm=arm):
                    self.assertNotIn("..", actual.parts)
                    self.assertTrue(actual.is_relative_to(out), (actual, out))
                roots.append(actual)
        self.assertEqual(len(set(roots)), 4)
