"""Workspace files use UTF-8 regardless of the invoking Python locale."""
import json
import os
from pathlib import Path
import subprocess
import sys


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/init_workspace.py"


def test_init_and_resume_unicode_workspace_under_ascii_locale(tmp_path):
    root = tmp_path / "workspace"
    product = "示例 Café"
    env = {**os.environ, "LC_ALL": "C", "PYTHONUTF8": "0",
           "PYTHONCOERCECLOCALE": "0", "PYTHONIOENCODING": "utf-8"}
    command = [sys.executable, str(SCRIPT), str(root), "--stage", "1",
               "--name", product, "--date", "20261219"]
    first = subprocess.run(command, env=env, capture_output=True, encoding="utf-8")
    assert first.returncode == 0, first.stderr
    assert json.loads(first.stdout)["resumed"] is False
    state = root / "state.json"
    readme = root / "rounds" / "20261219-s1" / "00-README.md"
    assert json.loads(state.read_text(encoding="utf-8"))["name"] == product
    assert product in readme.read_text(encoding="utf-8")
    baseline = state.read_bytes(), readme.read_bytes()
    second = subprocess.run(command, env=env, capture_output=True, encoding="utf-8")
    assert second.returncode == 0, second.stderr
    assert json.loads(second.stdout)["resumed"] is True
    assert (state.read_bytes(), readme.read_bytes()) == baseline
