"""Use offline benchmark CLI files; malformed measurements must not become claims."""
import json
import pathlib
import subprocess
import sys

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/bench_summary.py"


def call_summary(tmp_path, **change):
    row = {"product": "baseline", "scenario": "batch", "load": "normal",
           "concurrency": 1, "round": 1, "samples_ms": [0, 2], "rss_mb": 0}
    (tmp_path / "round.json").write_text(json.dumps(row | change), encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                          capture_output=True, text=True)


@pytest.mark.parametrize(("change", "field"), [
    ({"samples_ms": [1, -2]}, "samples_ms[1]"),
    ({"samples_ms": [float("nan")]}, "samples_ms[0]"),
    ({"samples_ms": [float("inf")]}, "samples_ms[0]"),
    ({"samples_ms": [True]}, "samples_ms[0]"),
    ({"rss_mb": -1}, "rss_mb"),
    ({"rss_mb": float("inf")}, "rss_mb"),
    ({"rss_mb": True}, "rss_mb"),
])
def test_unusable_measurements_do_not_become_report_rows(tmp_path, change, field):
    out = call_summary(tmp_path, **change)
    assert out.returncode == 1
    assert not out.stdout
    assert "round.json" in out.stderr and field in out.stderr
    assert "finite nonnegative" in out.stderr
    assert "Traceback" not in out.stderr


def test_zero_latency_and_memory_remain_numeric(tmp_path):
    out = call_summary(tmp_path)
    assert out.returncode == 0, out.stderr
    assert "| 2 | 1.00 | 1.90 | 1.98 | - | 0.0 | 0 | 1.00x |" in out.stdout


def test_markdown_label_values_keep_header_and_data_columns_aligned(tmp_path):
    out = call_summary(
        tmp_path, product="Desktop|Preview", scenario="local\r\nbatch",
        load="a\\|b", version="RC&1\rupdated",
    )
    assert out.returncode == 0, out.stderr
    heading, divider, row = out.stdout.splitlines()
    assert all(len(line.split("|")) == 15 for line in (heading, divider, row))
    assert heading.endswith("p50 vs Desktop&#124;Preview |")
    assert row.startswith("| local batch | a&#92;&#124;b | 1 | Desktop&#124;Preview | RC&amp;1 updated |")
    assert row.endswith("| 1.00x |")
