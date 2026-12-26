"""Windows local paths are not forwardable in report prose."""
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/check_report.py"


@pytest.mark.parametrize("path", [r"C:\work\notes.md", "D:/work/notes.md", r"Z:\\work\\notes.md"])
def test_windows_drive_absolute_paths_flagged(tmp_path, path):
    report = tmp_path / "report.md"
    report.write_text(f"Results: {path}\n", encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(report)],
                            capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 1
    assert "本机路径" in result.stdout


def test_windows_path_nonprose_and_relative_controls(tmp_path):
    report = tmp_path / "report.md"
    report.write_text(
        "Drive-relative command C:notes.md.\n"
        r"Example command `type C:\notes.md`." "\n"
        "Read [documentation](https://example.test/C:/guide).\n"
        "[Download](https://example.test/download/(docs)/D:/guide)\n"
        "```text\n"
        r"C:\work\notes.md" "\n"
        "```\n",
        encoding="utf-8",
    )
    result = subprocess.run([sys.executable, str(SCRIPT), str(report)],
                            capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("url", [
    "http://example.test/C:/guide",
    "https://example.test/download?q=D:/work",
    "https://[2001:db8::1]/C:/guide",
    "https://example.test/download/(docs)/D:/guide",
    "参考https://example.test/C:/guide",
])
def test_bare_http_url_with_drive_like_component_remains_forwardable(tmp_path, url):
    report = tmp_path / "report.md"
    report.write_text(f"Public document {url}\n", encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(report)],
                            capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 0, result.stdout
    report.write_text(f"Public document {url} and local file C:/work/notes.md\n",
                      encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(report)],
                            capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 1
    assert "本机路径" in result.stdout


@pytest.mark.parametrize("line", [
    "链接 https://example.test/doc；本地C:/work",
    "|https://example.test/doc|C:/work|",
])
def test_path_after_url_boundary(tmp_path, line):
    report = tmp_path / "report.md"
    report.write_text(line + "\n", encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(report)],
                            capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 1
    assert "本机路径" in result.stdout
