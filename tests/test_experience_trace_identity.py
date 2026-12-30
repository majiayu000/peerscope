"""Independent fallback walkthroughs must retain separately addressable traces."""
from itertools import product
from pathlib import Path
import re
import unittest

GUIDE = (Path(__file__).resolve().parents[1] / "skills" / "peerscope"
         / "references" / "eval-experience.md")


class FallbackTraceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guide = GUIDE.read_text(encoding="utf-8")
        cls.template = re.search(r"`(eval/experience/[^`]+/trace\.jsonl)`", guide)[1]

    def path_for(self, tool, persona, scenario, run_id):
        ids = {"product": tool, "persona": persona, "scenario": scenario, "run-id": run_id}
        return re.sub(r"<([^>]+)>", lambda part: ids[part[1]], self.template)

    def test_distinct_case_evidence_is_separately_addressable(self):
        cases = list(product(("tool-a", "tool-b"), ("new", "returning"), ("import", "export")))
        paths = {self.path_for(*case, "r1") for case in cases}
        self.assertEqual(len(paths), len(cases))

    def test_independent_recheck_keeps_the_original_trace(self):
        case = ("tool-a", "new", "import")
        self.assertNotEqual(self.path_for(*case, "r1"), self.path_for(*case, "r2"))
