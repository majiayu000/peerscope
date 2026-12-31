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
            skill = tmp_path / host / "skills" / name
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text(
                f"---\nname: {name}\ndescription: Fixture skill.\n---\nDo nothing.\n", encoding="utf-8"
            )
            present.add(name)

    result = subprocess.run(
        ["sh", "-ec", command + "\nprintf 'continued\\n'"],
        env={**os.environ, "HOME": str(tmp_path)}, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert lines[-1:] == ["continued"]
    assert {line for line in lines if line.startswith("fixture-")} == present


@pytest.mark.skipif(shutil.which("sh") is None, reason="POSIX shell example")
def test_discovery_ignores_unloadable_entries_and_preserves_skill_links(tmp_path):
    command = re.search(r"先用 `([^`]+)` 确认哪些可用", REFERENCE.read_text(encoding="utf-8"))[1]
    root = tmp_path / ".claude" / "skills"
    root.mkdir(parents=True)
    target = tmp_path / "synthetic source"
    target.mkdir()
    (target / "SKILL.md").write_text(
        "---\nname: linked\ndescription: Linked fixture.\n---\nDo nothing.\n", encoding="utf-8"
    )
    (root / "linked").symlink_to(target, target_is_directory=True)
    (root / "loose.txt").write_text("not a skill", encoding="utf-8")
    (root / "empty").mkdir()
    (root / "broken").symlink_to(tmp_path / "missing", target_is_directory=True)
    (root / "malformed" / "SKILL.md").mkdir(parents=True)

    result = subprocess.run(
        ["sh", "-ec", command + "\nprintf 'continued\\n'"],
        env={**os.environ, "HOME": str(tmp_path)}, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == ["linked", "continued"]
