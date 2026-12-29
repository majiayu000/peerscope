"""Workspace-only Markdown links do not survive a report hand-off."""
import subprocess
import sys
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/check_report.py"


CASES = [
    ("[results](evidence/trial.csv)", 1),
    ('[notes](../reviews/check.md "Review")', 1),
    ("[result](./eval/test.json)", 1),
    ("![plot](../../rounds/chart.png)", 1),
    ("[card](competitors/other.md)", 1),
    ("[trace](file:///tmp/example.csv)", 1),
    ("[trace](/tmp/peer-trial.csv)", 1),
    ('[source](</home/analyst/my report.md> "Report")', 1),
    (r"![plot](C:\work\chart.png)", 1),
    ("[chart](D:/work/chart.png)", 1),
    ("[public](https://example.test/tmp/peer-trial.csv)", 0),
    ("[relative](C:chart.png)", 0),
    ("[trace](<FILE:///tmp/one two.csv>)", 1),
    ("[results](https://example.test/evidence/trial.csv)", 0),
    ("[results](//example.test/reviews/check.md)", 0),
    ("[section](#evidence/table)", 0),
    ("[chapter](01-competitor-research.md#review)", 0),
    ("Syntax: `[results](evidence/trial.csv)`", 0),
    ("[public](https://example.test/eval/x) and [notes](reviews/round.md)", 1),
]


def test_check_workspace_link_destinations(tmp_path):
    report = tmp_path / "sample.md"
    for line, expected in CASES:
        report.write_text(line + "\n", encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(report)], capture_output=True, text=True, encoding="utf-8"
        )
        assert result.returncode == expected, (line, result.stdout, result.stderr)
        assert ("指向读者拿不到的文件" in result.stdout) == bool(expected)
