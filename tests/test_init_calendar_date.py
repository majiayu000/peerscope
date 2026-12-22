import datetime as dt
import json
import pathlib
import subprocess
import sys

import pytest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "skills" / "peerscope" / "scripts" / "init_workspace.py"


def init_workspace(root, *extra):
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(root), "--stage", "2", "--name", "demo", *extra],
        capture_output=True,
        text=True,
    )


@pytest.mark.parametrize("date", ["20260229", "20260431", "202641"])
def test_rejects_invalid_calendar_date_without_creating_workspace(tmp_path, date):
    root = tmp_path / "workspace"
    result = init_workspace(root, "--date", date)
    assert result.returncode == 2 and not root.exists(), (result.stdout, result.stderr)
    assert "--date" in result.stderr and "YYYYMMDD" in result.stderr


def test_leap_day_still_resumes_without_duplicate_round(tmp_path):
    arguments = ("--date", "20280229")
    assert init_workspace(tmp_path, *arguments).returncode == 0
    resumed = init_workspace(tmp_path, *arguments)
    assert resumed.returncode == 0, resumed.stderr
    assert json.loads(resumed.stdout)["resumed"]
    assert json.loads((tmp_path / "state.json").read_text())["rounds"] == ["20280229-s2"]


def test_default_date_uses_today(tmp_path):
    before = dt.date.today()
    result = init_workspace(tmp_path)
    assert result.returncode == 0, result.stderr
    valid = {d.strftime("%Y%m%d") + "-s2" for d in (before, dt.date.today())}
    assert pathlib.Path(json.loads(result.stdout)["round"]).name in valid
