import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


def test_renderer_only_closes_matching_fences(tmp_path):
    (tmp_path / "00-README.md").write_text(
        "~~~text\n# literal <heading>\n```\n~~~ caption\n~~~~\n"
        "# after\n````text\n```\n**literal**\n`````\n"
        "```python\nordinary\n```\n",
        encoding="utf-8",
    )
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    page = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "<pre>\n# literal &lt;heading&gt;\n```\n~~~ caption\n</pre>" in page
    assert "<h2>after</h2>" in page
    assert "<pre>\n```\n**literal**\n</pre>" in page
    assert "<pre>\nordinary\n</pre>" in page


def test_renderer_removes_only_shared_fence_indentation(tmp_path):
    (tmp_path / "00-README.md").write_text(
        "  ~~~text\n    first\n one\nplain\n  \tkept\n~~~\n"
        "```text\n  unchanged\n```\n# after\n",
        encoding="utf-8",
    )
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    page = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "<pre>\n  first\none\nplain\n\tkept\n</pre>" in page
    assert "<pre>\n  unchanged\n</pre>" in page
    assert "<h2>after</h2>" in page
