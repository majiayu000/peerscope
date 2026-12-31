"""Workspace CLI results remain machine-readable on narrow stdout streams."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/init_workspace.py"


@pytest.mark.parametrize("stream", ["ascii", "latin-1", "ascii:replace", "utf-8"])
def test_unicode_workspace_result_under_narrow_stdout(tmp_path, stream):
    encoding = stream.split(":")[0]
    root = tmp_path / "示例"
    command = [sys.executable, str(SCRIPT), str(root), "--stage", "1",
               "--name", "Café", "--date", "20261219"]
    env = {**os.environ, "PYTHONIOENCODING": stream}
    snapshots = []
    for resumed in (False, True):
        result = subprocess.run(command, env=env, capture_output=True)
        assert result.returncode == 0, result.stderr
        if encoding == "utf-8":
            assert "示例".encode("utf-8") in result.stdout
        output = json.loads(result.stdout.decode(encoding))
        assert output == {
            "workspace": str(root.resolve()),
            "round": str(root.resolve() / "rounds" / "20261219-s1"),
            "resumed": resumed, "previous_rounds": [],
            "premise_confirmed": False, "peers": 0, "tier": "standard",
        }
        assert json.loads((root / "state.json").read_text(encoding="utf-8"))["name"] == "Café"
        snapshots.append((root / "state.json").read_bytes())
    assert snapshots[0] == snapshots[1]
