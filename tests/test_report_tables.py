import subprocess
import sys
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


def render(tmp_path, header, row):
    md = f"{header}\n|:---|:---:|---:|\n{row}\n"
    (tmp_path / "00-README.md").write_text(md, encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return (tmp_path / "report.html").read_text(encoding="utf-8")


def test_preserves_empty_outer_cells(tmp_path):
    page = render(tmp_path, "||Peer||", "||42||")
    assert "<tr><th></th><th>Peer</th><th></th></tr>" in page
    assert "<tr><td></td><td>42</td><td></td></tr>" in page


def test_literal_pipes_do_not_shift_columns(tmp_path):
    page = render(tmp_path, r"|Key|A \| B|Default|", r"|view|`video` \| `ab` \| `matrix`|ab\|")
    assert "<th>Key</th><th>A | B</th><th>Default</th>" in page
    assert "<td>view</td><td><code>video</code> | <code>ab</code> | <code>matrix</code></td><td>ab|</td>" in page


def test_backslash_pairs_and_odd_escapes_before_pipes(tmp_path):
    page = render(tmp_path, "|A|B|C|", r"|one\\|two\\\|more|plain\\text" + "\\")
    assert "<td>one\\</td><td>two\\|more</td><td>plain\\\\text\\</td>" in page


def test_ordinary_row_without_closing_pipe(tmp_path):
    page = render(tmp_path, "| Key | Value | Other", "| Input | A & B | C")
    assert "<th>Key</th><th>Value</th><th>Other</th>" in page
    assert "<td>Input</td><td>A &amp; B</td><td>C</td>" in page


def test_delimiter_like_body_row_preserves_report_data(tmp_path):
    page = render(tmp_path, "| Name | Result | Notes |", "|---|:---:|---:|")
    assert "<th>Name</th><th>Result</th><th>Notes</th>" in page
    assert "<tr><td>---</td><td>:---:</td><td>---:</td></tr>" in page


def test_delimiter_like_header_preserves_column_labels(tmp_path):
    page = render(tmp_path, "|---|----|-----|", "| Clock | 42 | stable |")
    assert "<th>---</th><th>----</th><th>-----</th>" in page
    assert "<td>Clock</td><td>42</td><td>stable</td>" in page
