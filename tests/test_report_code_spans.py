"""Exercise code-span delimiters through the actual report builder."""
import subprocess
import sys
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


@pytest.mark.parametrize(("source", "expected"), [
    ("Command: ``printf '%s' '`literal`'``",
     "<p>Command: <code>printf &#x27;%s&#x27; &#x27;`literal`&#x27;</code></p>"),
    ("Template: ```value ``name`` [E4] **draft** <sample>```",
     "<p>Template: <code>value ``name`` [E4] **draft** &lt;sample&gt;</code></p>"),
    ("  [ordinary](https://example.test/notes) and `single`",
     '<p><a href="https://example.test/notes" target="_blank" rel="noopener">ordinary</a> and <code>single</code></p>'),
    ("Padding: `` `literal` ``", "<p>Padding: <code>`literal`</code></p>"),
    ("Unclosed: ``first `matched`", "<p>Unclosed: ``first <code>matched</code></p>"),
    ("Adjacent: ``one`` and `two` and ```three```",
     "<p>Adjacent: <code>one</code> and <code>two</code> and <code>three</code></p>"),
    ("Whitespace: ``   ``", "<p>Whitespace: <code>   </code></p>"),
    ("Literal: no code here", "<p>Literal: no code here</p>"),
])
def test_report_preserves_code_span_delimiters(tmp_path, source, expected):
    (tmp_path / "00-README.md").write_text("# Findings\n" + source + "\n", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(tmp_path)], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    page = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert expected in page
