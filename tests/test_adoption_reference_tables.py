"""Keep source commands and evidence caveats in their own GFM table cells."""

from pathlib import Path


GUIDE = Path(__file__).resolve().parents[1] / "skills/peerscope/references/adoption-sources.md"


def test_adoption_table_rows_match_their_header():
    text = GUIDE.read_text(encoding="utf-8")
    rows = (("周 commit 趋势", 6), ("发版频率 / 资产下载", 6), ("GitHub topic / 关键词搜索", 4))
    for label, width in rows:
        line = next(line for line in text.splitlines() if line.startswith(f"| {label} |"))
        # In GFM even a pipe in an inline code span splits a cell unless escaped.
        assert line.replace(r"\|", "").count("|") == width + 1, label
