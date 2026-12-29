import os
from pathlib import Path
import re
import shutil
import subprocess

import pytest


REFERENCE = Path(__file__).resolve().parents[1] / "skills/peerscope/references/reuse.md"


@pytest.mark.skipif(shutil.which("sh") is None, reason="POSIX shell example")
@pytest.mark.parametrize("mask", range(8))
def test_optional_hosts_do_not_abort_skill_discovery(tmp_path, mask):
    command = re.search(r"先用 `([^`]+)` 确认哪些可用", REFERENCE.read_text(encoding="utf-8"))[1]
    present = set()
    for bit, host in enumerate((".claude", ".codex", ".agents")):
        if mask & (1 << bit):
            name = f"fixture-{bit}"
            (tmp_path / host / "skills" / name).mkdir(parents=True)
            present.add(name)

    result = subprocess.run(
        ["sh", "-ec", command + "\nprintf 'continued\\n'"],
        env={**os.environ, "HOME": str(tmp_path)}, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert lines[-1:] == ["continued"]
    assert {line for line in lines if line.startswith("fixture-")} == present
