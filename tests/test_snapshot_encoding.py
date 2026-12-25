"""Snapshot JSONL files are UTF-8 even if the calling shell uses ASCII."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/adoption_stats.py"

# Exercise the actual command handler, replacing only the external data source
# and collection timestamp. No network or GitHub requests are made.
# Linux CPython decodes -c arguments using the process filesystem encoding;
# keep command source ASCII while constructing the real Unicode value inside it.
HARNESS = r"""
import sys
sys.path.insert(0, sys.argv[1])
import adoption_stats as stats
directory, stamp, value = sys.argv[2:]
stats.now_iso = lambda: stamp
stats.KINDS["hn"] = lambda name: [
    stats.row("hn", name, "stories_over_100pts", int(value), "all-time",
              "fixture", "\u4e2d\u6587")
]
sys.argv = [stats.__file__, "hn:sample", "--snapshot", directory]
raise SystemExit(stats.main())
"""


def collect(directory, stamp, value):
    env = dict(os.environ, LC_ALL="C", PYTHONUTF8="0",
               PYTHONCOERCECLOCALE="0", PYTHONIOENCODING="utf-8")
    return subprocess.run(
        [sys.executable, "-c", HARNESS, str(SCRIPT.parent), str(directory),
         stamp, str(value)], capture_output=True, env=env
    )


def test_write_and_resume_unicode_snapshot_under_ascii_locale(tmp_path):
    first = collect(tmp_path, "2026-10-01T00:00:00+00:00", 4)
    assert first.returncode == 0, first.stderr
    second = collect(tmp_path, "2026-10-03T00:00:00+00:00", 10)
    assert second.returncode == 0, second.stderr
    history = (tmp_path / "hn_sample.jsonl").read_bytes()
    assert history.count("中文".encode()) == 2
    saved = list(map(json.loads, history.decode("utf-8").splitlines()))
    assert [r["value"] for r in saved] == [4, 10]
    rows = list(map(json.loads, second.stdout.decode("utf-8").splitlines()))
    assert [(r["metric"], r["value"]) for r in rows] == [
        ("stories_over_100pts", 10), ("stories_over_100pts_delta", 6),
        ("stories_over_100pts_per_day", 3),
    ]
    assert all(r["caveat"] == "中文" for r in rows)


@pytest.mark.parametrize("ending", [b"", b"\n", b"\r\n"], ids=["no-newline", "lf", "crlf"])
def test_read_existing_utf8_snapshot_under_ascii_locale(tmp_path, ending):
    history = tmp_path / "hn_sample.jsonl"
    baseline = dict(kind="hn", name="sample", metric="stories_over_100pts",
                    value=12, window="all-time", source_url="fixture",
                    fetched_at="2026-10-01T00:00:00+00:00", caveat="旧记录")
    original = json.dumps(baseline, ensure_ascii=False).encode("utf-8") + ending
    history.write_bytes(original)
    result = collect(tmp_path, "2026-10-03T00:00:00+00:00", 10)
    assert result.returncode == 0, result.stderr
    rows = list(map(json.loads, result.stdout.decode("utf-8").splitlines()))
    assert [r["value"] for r in rows] == [10, -2, -1]
    saved = history.read_bytes()
    assert saved.startswith(original)
    assert [json.loads(line)["value"] for line in saved.splitlines()] == [12, 10]
    resumed = collect(tmp_path, "2026-10-05T00:00:00+00:00", 13)
    assert resumed.returncode == 0, resumed.stderr
    assert [json.loads(line)["value"] for line in resumed.stdout.splitlines()] == [13, 3, 1.5]
