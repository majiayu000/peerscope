"""Corrupt local history must not stop subsequent independent target collections."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/adoption_stats.py"
HARNESS = """
import sys
sys.path.insert(0, sys.argv[1])
import adoption_stats as stats
stats.now_iso = lambda: "2026-10-05T00:00:00+00:00"
stats.KINDS["hn"] = lambda name: [stats.row("hn", name, "stories_over_100pts", 12, "all-time", "fixture")]
sys.argv = [stats.__file__, *sys.argv[3:], "--snapshot", sys.argv[2]]
raise SystemExit(stats.main())
"""

def collect(directory, *targets):
    return subprocess.run([sys.executable, "-c", HARNESS, str(SCRIPT.parent), str(directory), *targets],
                          capture_output=True, encoding="utf-8")

def record(**changes):
    row = dict(kind="hn", name="broken", metric="stories_over_100pts", window="all-time",
               value=8, fetched_at="2026-10-01T00:00:00+00:00")
    return json.dumps(row | changes).encode() + b"\n"

@pytest.mark.parametrize("bad", [
    b'{"kind":', b'\xff', b'[]\n', b'{}\n',
    record(metric=[]), record(fetched_at="not-a-date"),
    record(fetched_at="2026-10-01T00:00:00"), record(window=None),
])
def test_corrupt_snapshot_isolated_and_unchanged(tmp_path, bad):
    history = tmp_path / "hn_broken.jsonl"
    original = record() + bad
    history.write_bytes(original)
    result = collect(tmp_path, "hn:broken", "hn:healthy")
    assert result.returncode == 0, result.stderr
    assert "Traceback" not in result.stderr
    rows = list(map(json.loads, result.stdout.splitlines()))
    assert [(r["name"], r["metric"]) for r in rows] == [
        ("broken", "error"), ("healthy", "stories_over_100pts")
    ]
    assert history.name in rows[0]["value"]
    assert history.read_bytes() == original
    assert json.loads((tmp_path / "hn_healthy.jsonl").read_text())["value"] == 12

def test_all_failed_targets_return_nonzero_without_mutation(tmp_path):
    history = tmp_path / "hn_broken.jsonl"
    history.write_bytes(b"{")
    result = collect(tmp_path, "hn:broken")
    assert result.returncode == 1
    assert "Traceback" not in result.stderr
    rows = list(map(json.loads, result.stdout.splitlines()))
    assert len(rows) == 1 and rows[0]["metric"] == "error"
    assert history.read_bytes() == b"{"

def test_valid_history_still_appends_and_compares(tmp_path):
    history = tmp_path / "hn_broken.jsonl"
    original = record()
    history.write_bytes(original)
    result = collect(tmp_path, "hn:broken", "hn:healthy")
    assert result.returncode == 0, result.stderr
    actual = [(r["metric"], r["value"]) for r in map(json.loads, result.stdout.splitlines())]
    assert actual == [("stories_over_100pts", 12), ("stories_over_100pts_delta", 4),
                      ("stories_over_100pts_per_day", 1), ("stories_over_100pts", 12)]
    assert history.read_bytes().startswith(original)
