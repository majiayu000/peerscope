import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


def test_optional_heading_closers_are_not_displayed(tmp_path):
    (tmp_path / "00-README.md").write_text(
        "# Results ###  \n## Compiler C#\n### Cost # sample\n# Status\t##\n#### ###\n",
        encoding="utf-8",
    )
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    page = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "<h2>Results</h2>" in page
    assert "<h3>Compiler C#</h3>" in page
    assert "<h4>Cost # sample</h4>" in page
    assert "<h2>Status</h2>" in page
    assert "<h5></h5>" in page
