"""Adoption JSONL stays usable on narrow stdout without losing other targets."""
import json
import os
import pathlib
import subprocess
import sys

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/adoption_stats.py"
HARNESS = r"""
import sys
sys.path.insert(0, sys.argv[1])
import adoption_stats as stats
directory, stamp, value = sys.argv[2:]
stats.now_iso = lambda: stamp
def forbidden(*args, **kwargs):
    raise AssertionError("live collection is forbidden in this fixture")
stats.fetch = stats.gh = forbidden
stats.KINDS["hn"] = lambda name: [
    stats.row("hn", name, "stories_over_100pts", int(value), "all-time",
              "fixture", "caf\u00e9 \u4e2d\u6587")
]
sys.argv = [stats.__file__, "hn:\u793a\u4f8b", "hn:second"]
if directory:
    sys.argv += ["--snapshot", directory]
raise SystemExit(stats.main())
"""


def collect(directory, encoding, stamp, value):
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING=encoding + ":strict")
    result = subprocess.run(
        [sys.executable, "-c", HARNESS, str(SCRIPT.parent),
         str(directory) if directory else "", stamp, str(value)],
        capture_output=True, env=env,
    )
    assert result.returncode == 0, result.stderr.decode("utf-8", errors="replace")
    return list(map(json.loads, result.stdout.decode(encoding).splitlines()))


@pytest.mark.parametrize("encoding", ["ascii", "utf-8"])
@pytest.mark.parametrize("snapshot", [False, True])
def test_unicode_rows_do_not_abort_independent_targets(tmp_path, encoding, snapshot):
    directory = tmp_path / "snapshots" if snapshot else None
    names = ["示例", "second"]
    rows = collect(directory, encoding, "2026-10-01T00:00:00+00:00", 3)
    assert [(r["name"], r["metric"], r["value"]) for r in rows] == [
        (name, "stories_over_100pts", 3) for name in names
    ]
    assert all(r["caveat"] == "café 中文" for r in rows)
    if not snapshot:
        return
    rows = collect(directory, encoding, "2026-10-03T00:00:00+00:00", 7)
    assert [(r["name"], r["metric"], r["value"]) for r in rows] == [
        (name, metric, value)
        for name in names
        for metric, value in (
            ("stories_over_100pts", 7),
            ("stories_over_100pts_delta", 4),
            ("stories_over_100pts_per_day", 2),
        )
    ]
    assert all(r["caveat"] == "café 中文" for r in rows)
    for name in names:
        history = (directory / f"hn_{name}.jsonl").read_text(encoding="utf-8")
        saved = list(map(json.loads, history.splitlines()))
        assert [r["value"] for r in saved] == [3, 7]
        assert all(r["name"] == name and r["caveat"] == "café 中文" for r in saved)
