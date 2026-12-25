"""First-response aggregation needs only the earliest qualifying timestamp."""
import importlib.util
import json
import sys
import tracemalloc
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

    # Fixtures are allocated before tracing: measure only the actual aggregation.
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
    monkeypatch.setattr(mod, "gh", lambda args: issues)
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "example/repo"])
    tracemalloc.start()
    try:
        assert mod.main() == 0
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    stats = json.loads(capsys.readouterr().out)
    assert stats["fetched"] == 4
    assert stats["first_response_sample_size"] == 2
    assert stats["median_hours_first_response_sampled"] == 4.0
    print(f"first-response aggregation peak bytes: {peak}")
    assert peak < 200_000
