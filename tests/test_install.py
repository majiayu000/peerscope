"""Run the documented installer with disposable host configurations."""
import os
from pathlib import Path
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "peerscope"


def install(home):
    return subprocess.run([str(ROOT / "install.sh")], env={**os.environ, "HOME": str(home)},
                          capture_output=True, text=True)


@pytest.mark.parametrize("host,other", [(".claude", ".codex"), (".codex", ".claude")])
def test_first_skill_install_and_rerun(tmp_path, host, other):
    (tmp_path / host).mkdir()
    link = tmp_path / host / "skills" / "peerscope"
    for _ in range(2):
        result = install(tmp_path)
        assert result.returncode == 0, result.stderr
        assert link.is_symlink()
        assert (link / "SKILL.md").samefile(SKILL / "SKILL.md")
        assert not (tmp_path / other).exists()


def test_no_host_is_an_actionable_failure(tmp_path):
    result = install(tmp_path)
    assert result.returncode != 0
    assert "no host" in result.stderr.lower()
    assert list(tmp_path.iterdir()) == []


def test_existing_skill_is_preserved_while_other_host_installs(tmp_path):
    existing = tmp_path / ".claude" / "skills" / "peerscope"
    existing.mkdir(parents=True)
    marker = existing / "SKILL.md"
    marker.write_text("user copy", encoding="utf-8")
    (tmp_path / ".codex").mkdir()
    result = install(tmp_path)
    assert result.returncode == 0, result.stderr
    assert marker.read_text(encoding="utf-8") == "user copy"
    assert not existing.is_symlink()
    assert (tmp_path / ".codex" / "skills" / "peerscope").samefile(SKILL)
