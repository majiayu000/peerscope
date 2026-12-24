"""The recursive report checker must distinguish Markdown files from directories."""
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/check_report.py"


def run(root):
    return subprocess.run([sys.executable, str(SCRIPT), str(root)], capture_output=True,
                          encoding="utf-8")


def test_markdown_named_directory_does_not_abort_clean_round(tmp_path):
    nested = tmp_path / "notes.md"
    nested.mkdir()
    (nested / "findings.md").write_text("已核对结果。\n", encoding="utf-8")
    proc = run(tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "没有发现问题" in proc.stderr


def test_markdown_named_directory_does_not_hide_nested_findings(tmp_path):
    nested = tmp_path / "notes.md"
    nested.mkdir()
    (nested / "findings.md").write_text("明细数据随工作区存档。\n", encoding="utf-8")
    ignored = tmp_path / "evidence" / "raw.md"
    ignored.mkdir(parents=True)
    (ignored / "raw-notes.md").write_text("明细数据随工作区存档。\n", encoding="utf-8")
    proc = run(tmp_path)
    assert proc.returncode == 1
    assert "Traceback" not in proc.stderr
    assert "1 处需要改" in proc.stderr
    assert proc.stdout.startswith("notes.md/findings.md:1\t")
    assert "raw-notes.md" not in proc.stdout
