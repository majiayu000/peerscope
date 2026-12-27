"""Blind graders can omit the same criterion on both sides of a comparison."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "evals" / "aggregate.py"


def score(run, planned, marks):
    key = {"smoke": {"with": "Y", "without": "X", "graders": planned}}
    (run / "blind-key.json").write_text(json.dumps(key), encoding="utf-8")
    pair = {arm: {"grades": {name: {"pass": passed} for name, passed in marks},
                  "useful": 3} for arm in ("X", "Y")}
    (run / "grade-smoke.json").write_text(json.dumps(pair), encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPT), str(run)], capture_output=True, text=True)


@pytest.mark.parametrize(("marks", "missing", "unexpected"), [
    ([("env-ok", True)], ["report-exists"], []),
    ([("env-ok", True), ("invented", True)], ["report-exists"], ["invented"]),
    ([("env-ok", True), ("report-exists", False), ("bonus", True)], [], ["bonus"]),
])
def test_shared_grader_drift_cannot_publish_a_score(tmp_path, marks, missing, unexpected):
    summary = tmp_path / "summary.json"
    summary.write_text("previous", encoding="utf-8")
    out = score(tmp_path, ["env-ok", "report-exists"], marks)
    assert out.returncode == 1 and not out.stdout
    assert out.stderr.strip() == (
        f"smoke: grades differ from blind-key.json: missing={missing!r}, unexpected={unexpected!r}"
    )
    assert summary.read_text(encoding="utf-8") == "previous"


@pytest.mark.parametrize("invalid", [None, "env-ok", [], ["env-ok", "env-ok"], ["  "], [{}]])
def test_malformed_plan_is_not_silently_ignored(tmp_path, invalid):
    out = score(tmp_path, invalid, [("env-ok", True)])
    assert out.returncode == 1 and not out.stdout
    assert "smoke: graders in blind-key.json" in out.stderr and "Traceback" not in out.stderr
    assert not (tmp_path / "summary.json").exists()


def test_pinned_rubric_is_order_independent(tmp_path):
    out = score(tmp_path, ["report-exists", "env-ok"], [("env-ok", False), ("report-exists", True)])
    assert out.returncode == 0, out.stderr
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert summary["totals"] == {"with": [1, 2, 3, 1], "without": [1, 2, 3, 1]}
