"""The offline HTML report's UTF-8 files don't depend on Python's locale."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


@pytest.mark.parametrize("title,heading", [
    ("对比 Café", "Overview"),
    ("Report", "结果 Café"),
    ("Report", "Overview"),
])
def test_report_files_under_ascii_locale(tmp_path, title, heading):
    (tmp_path / "report.json").write_text(
        json.dumps({"title": title}, ensure_ascii=False), encoding="utf-8"
    )
    (tmp_path / "00-README.md").write_text(f"# {heading}\n", encoding="utf-8")
    command = [sys.executable, str(SCRIPT), str(tmp_path)]
    env = {**os.environ, "LC_ALL": "C", "PYTHONUTF8": "0",
           "PYTHONCOERCECLOCALE": "0", "PYTHONIOENCODING": "utf-8"}
    # With this environment open() defaults to ASCII, including for ASCII-only
    # inputs: the rendered page itself still has built-in Chinese UI strings.
    baseline = subprocess.run(command, env={**env, "PYTHONUTF8": "1"},
                              capture_output=True, encoding="utf-8", check=True)
    output = tmp_path / "report.html"
    reference = output.read_bytes()
    output.unlink()
    result = subprocess.run(command, env=env, capture_output=True, encoding="utf-8")
    assert result.returncode == 0, result.stderr
    assert output.read_bytes() == reference
    assert json.loads(result.stdout) == json.loads(baseline.stdout)
    rendered = reference.decode("utf-8")
    assert f"<title>{title}</title>" in rendered
    assert f"<h2>{heading}</h2>" in rendered


def test_missing_unicode_media_receipt_on_ascii_stdout(tmp_path):
    missing = "media/夜景.png"
    data = {"samples": [{"id": "s1", "input": {"src": missing}, "variants": []}]}
    (tmp_path / "report.json").write_text(json.dumps(data), encoding="utf-8")
    env = {**os.environ, "LC_ALL": "C", "PYTHONUTF8": "0",
           "PYTHONCOERCECLOCALE": "0", "PYTHONIOENCODING": "ascii:strict"}
    run = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], env=env, capture_output=True)
    assert run.returncode == 0, run.stderr
    assert json.loads(run.stdout.decode("ascii"))["missing_media"] == [missing]
    assert (tmp_path / "report.html").is_file()


def test_inline_code_stays_literal_when_rendering_evidence():
    import runpy

    inline = runpy.run_path(str(SCRIPT))["inline"]
    result = inline('**Use `x`**: `[E4] **draft** <sample>` vs [E4]')
    assert result == (
        '<strong>Use <code>x</code></strong>: <code>[E4] **draft** &lt;sample&gt;</code>'
        ' vs <span class="ev ev-E4">E4</span>'
    )


@pytest.mark.parametrize("bom_file", ["report.json", "00-README.md", "01-competitor-research.md"])
def test_utf8_bom_report_inputs_match_plain_utf8(tmp_path, bom_file):
    # Editors such as Windows Notepad may save UTF-8 report inputs with a BOM.
    inputs = {
        "report.json": json.dumps({"title": "报告", "samples": []}, ensure_ascii=False),
        "00-README.md": "# 结果\n正文\n",
        "01-competitor-research.md": " \n",
    }
    for name, content in inputs.items():
        (tmp_path / name).write_text(content, encoding="utf-8")
    command = [sys.executable, str(SCRIPT), str(tmp_path)]
    baseline = subprocess.run(command, capture_output=True, check=True)
    page = (tmp_path / "report.html").read_bytes()
    (tmp_path / bom_file).write_text(inputs[bom_file], encoding="utf-8-sig")
    result = subprocess.run(command, capture_output=True)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "report.html").read_bytes() == page
    assert json.loads(result.stdout) == json.loads(baseline.stdout)
