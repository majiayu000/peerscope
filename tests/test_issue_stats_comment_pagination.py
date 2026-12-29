"""First-response sampling must see replies beyond gh issue list's comment cap."""
import contextlib
import datetime as dt
import importlib.util
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/issue_stats.py"


def comment(login, hour):
    return {"author": {"login": login}, "createdAt": f"2026-06-01T{hour:02}:00:00Z"}


def issue(number, comments, opener="owner"):
    return {
        "number": number, "title": f"Sample {number}", "state": "OPEN",
        "author": {"login": opener}, "createdAt": "2026-06-01T00:00:00Z",
        "updatedAt": "2026-06-01T12:00:00Z", "closedAt": None,
        "comments": comments, "labels": [], "reactionGroups": [],
        "url": f"https://example.invalid/{number}",
    }


class FrozenClock(dt.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 6, 1, 12, tzinfo=tz)


class IssueCommentPaginationTests(unittest.TestCase):
    def collect(self, issues, pages, sample=30):
        spec = importlib.util.spec_from_file_location("issue_stats_pagination", SCRIPT)
        stats = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(stats)
        looked_up = []

        def fixture(args):
            if args[:2] == ["issue", "list"]:
                return issues
            self.assertEqual(args[:2], ["issue", "view"])
            number = int(args[2])
            self.assertEqual(args[3:], ["-R", "example/repo", "--json", "comments"])
            looked_up.append(number)
            return {"comments": pages[number]}

        output = io.StringIO()
        with patch.object(stats.dt, "datetime", FrozenClock), \
                patch.object(stats, "gh", side_effect=fixture), \
                patch.object(sys, "argv", [str(SCRIPT), "example/repo",
                                           "--sample-comments", str(sample)]), \
                contextlib.redirect_stdout(output):
            self.assertEqual(stats.main(), 0)
        result = json.loads(output.getvalue())
        return (result["median_hours_first_response_sampled"],
                result["first_response_sample_size"], looked_up)

    def test_reply_after_first_page_changes_median(self):
        capped = [comment("owner", 1)] * 100
        issues = [issue(1, [comment("reader", 2)]), issue(2, capped)]
        full = capped + [comment("reader", 10)]
        self.assertEqual(self.collect(issues, {2: full}), (6.0, 2, [2]))

    def test_exact_cap_preserves_existing_first_reply(self):
        full = [comment("owner", 1)] * 99 + [comment("reader", 2)]
        self.assertEqual(self.collect([issue(1, full)], {1: full}), (2.0, 1, [1]))

    def test_avoid_fetching_unsampled_or_unidentifiable_issues(self):
        capped = [comment("owner", 1)] * 100
        issues = [issue(1, [comment("reader", 2)]),
                  issue(2, capped, opener=None), issue(3, capped)]
        self.assertEqual(self.collect(issues, {}, sample=2), (2.0, 1, []))
        self.assertEqual(self.collect(issues, {}, sample=0), (None, 0, []))
