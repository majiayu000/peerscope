"""Unpaired surrogate escapes cannot become partial Markdown evidence."""
import json
import os
import pathlib
import subprocess
import sys

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/bench_summary.py"


def report(tmp_path, label, field, *, late):
    row = {"product": "baseline", "scenario": "sample", "load": "normal",
           "concurrency": 1, "version": "v1", "round": 1, "samples_ms": [2, 4]}
    if late:
        (tmp_path / "first.json").write_text(json.dumps(row), encoding="utf-8")
        row["round"] = 2
    row[field] = label
    bad = tmp_path / "last.json"
    bad.write_text(json.dumps(row), encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(tmp_path)],
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        capture_output=True, text=True,
    )


@pytest.mark.parametrize("field", ["scenario", "load", "product", "version"])
@pytest.mark.parametrize("surrogate", ["\ud800", "\udfff"])
@pytest.mark.parametrize("late", [False, True])
def test_invalid_label_never_writes_partial_evidence(tmp_path, field, surrogate, late):
    result = report(tmp_path, "label" + surrogate, field, late=late)
    assert result.returncode == 1
    assert not result.stdout
    assert "last.json" in result.stderr
    assert field in result.stderr and "invalid Unicode" in result.stderr
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize("field", ["scenario", "load", "product", "version"])
def test_valid_escaped_pair_and_non_ascii_label(tmp_path, field):
    label = "样本😀"
    result = report(tmp_path, label, field, late=False)
    assert result.returncode == 0, result.stderr
    assert label in result.stdout
    assert len(result.stdout.splitlines()) == 3
