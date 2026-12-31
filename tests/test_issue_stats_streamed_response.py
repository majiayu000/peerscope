"""First-response aggregation needs only the earliest qualifying timestamp."""
import importlib.util
import json
import sys
import weakref
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/issue_stats.py"


def test_first_response_streams_qualifying_timestamps(monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("issue_stats_stream", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    def comment(login, stamp):
        return {"author": {"login": login}, "createdAt": stamp}

    def issue(number, comments):
        return {
            "number": number, "title": f"issue {number}", "state": "OPEN",
            "author": {"login": "author"}, "createdAt": "2026-01-01T00:00:00Z",
            "updatedAt": "2026-01-01T00:00:00Z", "url": f"https://example.invalid/{number}",
            "comments": comments,
        }

    issues = [
        issue(1, [comment("reader", "2026-01-01T09:00:00Z")] * 8192 + [
            comment("AUTHOR", "2026-01-01T00:01:00Z"),
            comment("undated", None),
            comment(None, "2026-01-01T00:02:00Z"),
            comment("reader", "2026-01-01T05:00:00+02:00"),
        ]),
        issue(2, [comment("other", "2026-01-01T05:00:00Z")]),
        issue(3, [comment("AUTHOR", "2026-01-01T01:00:00Z")]),
        issue(4, [comment("other", None)]),
    ]
    def fixture(args):
        if args[:2] == ["issue", "list"]:
            return [{**row, "comments": row["comments"][:100]} for row in issues]
        assert args[:2] == ["issue", "view"]
        number = int(args[2])
        assert args[3:] == ["-R", "example/repo", "--json", "comments"]
        return {"comments": next(row["comments"] for row in issues if row["number"] == number)}

    monkeypatch.setattr(mod, "gh", fixture)
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "example/repo"])
    # Count live parsed timestamps, not allocations by the interpreter or other tests.
    class TrackedStamp(mod.dt.datetime):
        pass

    parse = mod.ts
    live = weakref.WeakValueDictionary()
    peak = 0

    def tracked_ts(raw):
        nonlocal peak
        value = parse(raw)
        if value is None:
            return None
        stamp = TrackedStamp.fromisoformat(value.isoformat())
        live[id(stamp)] = stamp
        peak = max(peak, len(live))
        return stamp

    monkeypatch.setattr(mod, "ts", tracked_ts)
    assert mod.main() == 0
    stats = json.loads(capsys.readouterr().out)
    assert stats["fetched"] == 4
    assert stats["first_response_sample_size"] == 2
    assert stats["median_hours_first_response_sampled"] == 4.0
    # Streaming keeps only a handful, even across 8,192 qualifying replies.
    assert 0 < peak < 8, f"{peak} parsed timestamps live at once"
