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


@pytest.mark.parametrize("relative_chain", [False, True])
def test_installer_follows_its_own_symlink(tmp_path, relative_chain):
    host = tmp_path / ".claude"
    host.mkdir()
    bindir = tmp_path / "my bin"
    bindir.mkdir()
    entry = bindir / "install-peer"
    if relative_chain:
        nested = bindir / "links"
        nested.mkdir()
        (nested / "run").symlink_to(os.path.relpath(ROOT / "install.sh", nested))
        entry.symlink_to("links/run")
    else:
        entry.symlink_to(ROOT / "install.sh")
    result = subprocess.run([str(entry)], env={**os.environ, "HOME": str(tmp_path)},
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert (host / "skills" / "peerscope" / "SKILL.md").samefile(SKILL / "SKILL.md")


def test_incomplete_checkout_preserves_working_link(tmp_path):
    checkout = tmp_path / "incomplete"
    checkout.mkdir()
    script = checkout / "install.sh"
    script.write_bytes((ROOT / "install.sh").read_bytes())
    script.chmod(0o755)
    link = tmp_path / ".codex" / "skills" / "peerscope"
    link.parent.mkdir(parents=True)
    link.symlink_to(SKILL, target_is_directory=True)
    result = subprocess.run([str(script)], env={**os.environ, "HOME": str(tmp_path)},
                            capture_output=True, text=True)
    assert result.returncode != 0
    assert "SKILL.md" in result.stderr
    assert link.samefile(SKILL)


@pytest.mark.parametrize("kind,other,success", [
    ("file", False, False), ("empty-dir", False, False),
    ("manual-copy", False, True), ("file", True, True),
])
def test_existing_entry_only_counts_when_a_host_can_load_the_skill(tmp_path, kind, other, success):
    existing = tmp_path / ".claude" / "skills" / "peerscope"
    existing.parent.mkdir(parents=True)
    if kind == "file":
        existing.write_text("keep", encoding="utf-8")
    else:
        existing.mkdir()
        if kind == "manual-copy":
            (existing / "SKILL.md").write_text("user copy", encoding="utf-8")
    if other:
        (tmp_path / ".codex").mkdir()

    result = install(tmp_path)

    assert result.returncode == (0 if success else 1), result.stderr
    assert not existing.is_symlink()
    if kind == "file":
        assert existing.read_text(encoding="utf-8") == "keep"
    elif kind == "empty-dir":
        assert list(existing.iterdir()) == []
    else:
        assert (existing / "SKILL.md").read_text(encoding="utf-8") == "user copy"
    if other:
        assert (tmp_path / ".codex" / "skills" / "peerscope").samefile(SKILL)
    if not success:
        assert "conflicting entry" in result.stderr
