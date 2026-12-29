"""Regression for the raw status vocabulary in the shipped compatibility protocol."""
from pathlib import Path
import re
import unittest

DOC = Path(__file__).resolve().parents[1] / "skills/peerscope/references/eval-compat.md"


class CompatibilityProtocolTest(unittest.TestCase):
    def test_planned_cells_have_distinct_recordable_outcomes(self):
        guide = DOC.read_text(encoding="utf-8")
        statuses = set(re.search(r'result:"([^"]+)"', guide)[1].split("|"))
        # An unavailable planned device is applicable, but was never tested.
        fixtures = {
            "completed": "pass", "workaround": "partial", "broken": "fail",
            "not applicable": "n/a", "no device": "untested",
        }
        for scenario, status in fixtures.items():
            with self.subTest(scenario=scenario):
                self.assertIn(status, statuses)
