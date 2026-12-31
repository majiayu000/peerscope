"""A score summary must never overwrite the inputs it just aggregated."""
import json
import subprocess
import sys
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "evals" / "aggregate.py"


@pytest.mark.parametrize("filename", ["blind-key.json", "grade-first.json", "grade-second.json"])
@pytest.mark.parametrize("reverse", [False, True])
def test_summary_cannot_overwrite_its_own_input(tmp_path, filename, reverse):
    key = {
        "first": {"with": "X", "without": "Y"},
        "second": {"with": "Y", "without": "X"},
    }
    arm = {"grades": {"demo": {"pass": True}}, "useful": 4}
    grades = {"X": arm, "Y": arm}
    inputs = {"blind-key.json": key, "grade-first.json": grades, "grade-second.json": grades}
    for name, value in inputs.items():
        (tmp_path / name).write_text(json.dumps(value), encoding="utf-8")

    summary = tmp_path / "summary.json"
    selected = tmp_path / filename
    if reverse:
        selected.rename(summary)
        alias, target = selected, summary
    else:
        alias, target = summary, selected
    try:
        alias.symlink_to(target.name)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"symlinks unavailable: {exc}")
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    args = [sys.executable, str(SCRIPT), str(tmp_path)]
    result = subprocess.run(args, capture_output=True, text=True)

    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before
    assert alias.is_symlink() and alias.readlink() == Path(target.name)
    assert result.returncode == 1
    assert not result.stdout
    assert result.stderr.strip() == f"summary.json: output aliases evaluation input {filename}"

    # Use the same intact inputs again, with an independent output file.
    alias.unlink()
    if reverse:
        summary.rename(selected)
    retry = subprocess.run(args, capture_output=True, text=True, check=True)
    assert "with: 2/2 (100%)" in retry.stdout
    assert json.loads(summary.read_text(encoding="utf-8"))["totals"] == {
        "with": [2, 2, 8, 2], "without": [2, 2, 8, 2],
    }
    assert all((tmp_path / name).read_bytes() == before[name] for name in inputs)
