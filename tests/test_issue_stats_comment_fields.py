"""Disabled first-response sampling does not request unused comment payloads."""
import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/issue_stats.py"


@pytest.mark.parametrize("sample,expected_median,expected_size", [
    (0, None, 0), (1, 4.0, 1), (2, 6.0, 2), (None, 6.0, 2),
])
def test_comment_fields_follow_sampling(tmp_path, monkeypatch, capsys,
                                        sample, expected_median, expected_size):
    spec = importlib.util.spec_from_file_location("issue_stats_fields", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    class FrozenClock(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 6, 1, 12, tzinfo=tz)

    monkeypatch.setattr(mod.dt, "datetime", FrozenClock)
    issues = [
        {
            "number": 1, "title": "Stale bug", "state": "OPEN",
            "author": {"login": "owner"}, "createdAt": "2026-01-01T00:00:00Z",
            "updatedAt": "2026-01-02T00:00:00Z", "closedAt": None,
            "labels": [{"name": "bug"}],
            "reactionGroups": [{"users": {"totalCount": 3}}],
            "url": "https://example.invalid/1",
            "comments": [{"author": {"login": "reader"}, "createdAt": "2026-01-01T04:00:00Z"}],
        },
        {
            "number": 2, "title": "Closed feature", "state": "CLOSED",
            "author": {"login": "owner"}, "createdAt": "2026-01-01T00:00:00Z",
            "updatedAt": "2026-01-03T00:00:00Z", "closedAt": "2026-01-03T00:00:00Z",
            "labels": [{"name": "enhancement"}], "reactionGroups": [],
            "url": "https://example.invalid/2",
            "comments": [{"author": {"login": "reader"}, "createdAt": "2026-01-01T08:00:00Z"}],
        },
    ]
    # Use the real subprocess path and return only requested fields, as gh does.
    fixture = tmp_path / "issues.json"
    fixture.write_text(json.dumps(issues), encoding="utf-8")
    args_file = tmp_path / "args.json"
    gh = tmp_path / "gh"
    gh.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        "from pathlib import Path\n"
        f"Path({str(args_file)!r}).write_text(json.dumps(sys.argv[1:]))\n"
        f"issues = json.loads(Path({str(fixture)!r}).read_text())\n"
        "fields = sys.argv[sys.argv.index('--json') + 1].split(',')\n"
        "print(json.dumps([{k: issue[k] for k in fields} for issue in issues]))\n",
        encoding="utf-8",
    )
    gh.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path))
    argv = [str(SCRIPT), "example/repo", "--limit", "2"]
    if sample is not None:
        argv += ["--sample-comments", str(sample)]
    monkeypatch.setattr(sys, "argv", argv)
    assert mod.main() == 0
    stats = json.loads(capsys.readouterr().out)
    assert stats == {
        "repo": "example/repo",
        "window_days": 180,
        "fetched": 2,
        "truncated": True,
        "open": 1,
        "closed": 1,
        "median_days_to_close": 2.0,
        "median_hours_first_response_sampled": expected_median,
        "first_response_sample_size": expected_size,
        "stale_open_share": 1.0,
        "bug_share": 0.5,
        "feature_share": 0.5,
        "top_reacted_open": [
            {"n": 1, "title": "Stale bug", "reactions": 3, "url": "https://example.invalid/1"}
        ],
        "collected_at": "2026-06-01T12:00:00+00:00",
        "evidence_level": "E3",
    }
    fields = "number,title,author,state,createdAt,closedAt,updatedAt,labels,reactionGroups,url"
    if sample != 0:
        fields += ",comments"
    assert json.loads(args_file.read_text()) == [
        "issue", "list", "-R", "example/repo", "--state", "all", "--limit", "2",
        "--search", "created:>=2025-12-03", "--json", fields,
    ]
