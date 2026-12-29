"""Every requested adoption target produces a measurement or an explicit diagnostic."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/adoption_stats.py"


class EmptyAdoptionTargetTest(unittest.TestCase):
    def collect(self, *targets):
        spec = importlib.util.spec_from_file_location("adoption_empty_measurements", SCRIPT)
        stats = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(stats)

        def fixture(url, *args, **kwargs):
            if url.startswith("https://tranco-list.eu/"):
                return {"ranks": []}
            if url.startswith("https://formulae.brew.sh/"):
                return {"analytics": {}}
            if url.startswith("https://huggingface.co/api/models/"):
                name = url.partition("?")[0].rsplit("/", 1)[-1]
                return {"absent": {}, "nulls": {"downloads": None, "likes": None},
                        "partial": {"downloads": 0}}[name]
            if url.startswith("https://hn.algolia.com/"):
                return {"nbHits": 0}
            raise AssertionError(url)

        output = io.StringIO()
        with patch.object(stats, "fetch", side_effect=fixture), \
                patch.object(sys, "argv", [str(SCRIPT), *targets]), \
                contextlib.redirect_stdout(output):
            status = stats.main()
        rows = [json.loads(line) for line in output.getvalue().splitlines()]
        for row in rows:
            if row["kind"] in {"domain", "brew"}:
                self.assertIn("source returned no measurements", row["value"])
        return status, [(r["kind"], r["name"], r["metric"]) for r in rows], rows

    def test_empty_only(self):
        status, keys, _ = self.collect("domain:none.invalid")
        self.assertEqual(status, 1)
        self.assertEqual(keys, [("domain", "none.invalid", "error")])

    def test_all_targets_without_measurements(self):
        status, keys, _ = self.collect("domain:none.invalid", "brew:no-stats")
        self.assertEqual(status, 1)
        self.assertEqual(keys, [("domain", "none.invalid", "error"), ("brew", "no-stats", "error")])

    def test_empty_then_observed_zero(self):
        status, keys, rows = self.collect("domain:none.invalid", "hn:sample")
        self.assertEqual(status, 0)
        self.assertEqual(keys, [("domain", "none.invalid", "error"),
                                ("hn", "sample", "stories_over_100pts")])
        self.assertEqual(rows[1]["value"], 0)

    def test_unknown_and_empty_are_not_partial_success(self):
        status, keys, _ = self.collect("unsupported:sample", "domain:none.invalid")
        self.assertEqual(status, 1)
        self.assertEqual(keys, [("unsupported", "sample", "error"), ("domain", "none.invalid", "error")])

    def test_observed_zero_alone_still_succeeds(self):
        status, keys, rows = self.collect("hn:sample")
        self.assertEqual(status, 0)
        self.assertEqual(keys, [("hn", "sample", "stories_over_100pts")])
        self.assertEqual(rows[0]["value"], 0)

    def test_absent_and_null_source_fields_are_not_measurements(self):
        for name in ("absent", "nulls"):
            with self.subTest(name=name):
                status, keys, rows = self.collect(f"hf:example/{name}")
                self.assertEqual(status, 1)
                self.assertEqual(keys, [("hf", f"example/{name}", "error")])
                self.assertIn("source returned no measurements", rows[0]["value"])

    def test_unavailable_target_does_not_hide_partially_measured_target(self):
        status, _, rows = self.collect("hf:example/nulls", "hf:example/partial")
        self.assertEqual(status, 0)
        self.assertEqual([(r["name"], r["metric"], r["window"], r["value"])
                          for r in rows[1:]], [
            ("example/partial", "downloads", "30d", 0),
            ("example/partial", "downloads", "all-time", None),
            ("example/partial", "likes", "all-time", None),
        ])
        self.assertEqual(rows[0]["metric"], "error")
