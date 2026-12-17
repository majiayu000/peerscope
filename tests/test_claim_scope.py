import subprocess
import sys
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/scan_claims.py"


@pytest.mark.parametrize("parent", ["evidence", "reviews", "workspace"])
def test_only_exclude_evidence_and_reviews_inside_the_round(tmp_path, parent):
    root = tmp_path / parent / "rounds" / "demo"
    for name in ("00-README.md", "notes/reviews-v2/plan.md", "evidence/raw.md",
                 "reviews/draft.md", "notes/evidence/data.md", "notes/reviews/followup.md"):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("摘要\n处理更快 [E1]\n不能说领先\n", encoding="utf-8")

    result = subprocess.run([sys.executable, str(SCRIPT), str(root)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert [line.split("\t", 1)[0] for line in result.stdout.splitlines()] == [
        "00-README.md:2", f"{Path('notes/reviews-v2/plan.md')}:2"
    ]
    assert "2 条强结论" in result.stderr
