"""Hacker News evidence must link to the exact item it names."""
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "peerscope" / "scripts" / "check_report.py"


@pytest.mark.parametrize(("text", "expected"), [
    ("[HN 1234567](https://news.ycombinator.com/item?id=12345678)", 1),
    ("[HN 1234567](https://example.com/item?id=1234567)", 1),
    ("[HN 1234567](https://example.com/go?next=https://news.ycombinator.com/item?id=1234567)", 1),
    ("[HN 1234567](https://news.ycombinator.com/item?id=1234567)", 0),
    ("HN 1234567。参见 https://news.ycombinator.com/item?id=1234567&foo=bar", 0),
    ("HN 1234567：详见：https://news.ycombinator.com/item?id=1234567。", 0),
    ("HN 1234567，详见https://news.ycombinator.com/item?id=1234567。", 0),
    ("[HN 1234567](https://example.com/go?next=详见https://news.ycombinator.com/item?id=1234567)", 1),
    ("HN 1234567: https://news.ycombinator.com/item?id=1234567.", 0),
    ("[HN 1234567](https://news.ycombinator.com/item?id=1234567suffix)", 1),
])
def test_hn_reference_matches_an_exact_item_link(tmp_path, text, expected):
    report = tmp_path / "draft.md"
    report.write_text(text + "\n", encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(report)], capture_output=True, text=True)
    assert result.returncode == expected, result.stdout + result.stderr
    if expected:
        assert "draft.md:1\t" in result.stdout and "HN 编号没有链接" in result.stdout
