"""A single comparison cell must not mix stale and current version measurements."""
import json
import pathlib
import subprocess
import sys

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/bench_summary.py"


def run_summary(tmp_path, rows):
    for i, (product, version, samples) in enumerate(rows):
        data = {"product": product, "scenario": "batch", "load": "1KB",
                "concurrency": 1, "round": i + 1, "version": version,
                "samples_ms": samples}
        (tmp_path / f"round-{i}.json").write_text(json.dumps(data), encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPT), str(tmp_path), "--baseline", "base"],
                          capture_output=True, text=True)


@pytest.mark.parametrize("mixed_product", ["base", "peer"])
def test_reject_mixed_versions_before_comparing(tmp_path, mixed_product):
    # A stale fast version and a slow current version make the mixed p50
    # unrepresentative of either version, even when all measurements are valid.
    rows = [("base", "1", [10, 10]), ("peer", "2", [20, 20]),
            (mixed_product, "old", [1, 1])]
    out = run_summary(tmp_path, rows)
    assert out.returncode == 1
    assert not out.stdout
    assert "round-2.json" in out.stderr
    assert mixed_product in out.stderr and "mixed versions" in out.stderr
    assert "old" in out.stderr and "Traceback" not in out.stderr


def test_distinct_products_and_same_version_rounds_remain_comparable(tmp_path):
    out = run_summary(tmp_path, [("base", "1", [10]), ("base", "1", [10]),
                                 ("peer", "2", [20]), ("peer", "2", [20])])
    assert out.returncode == 0, out.stderr
    assert "| base | 1 | 2 | 10.00 |" in out.stdout
    assert "| peer | 2 | 2 | 20.00 |" in out.stdout
    assert out.stdout.splitlines()[-1].endswith("| 2.00x |")
