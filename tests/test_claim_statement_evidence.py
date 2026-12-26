"""A reviewer should see the evidence attached to each individual assertion."""
from pathlib import Path
import subprocess
import sys

import pytest


SCAN = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/scan_claims.py"


@pytest.mark.parametrize("boundary", ["。", "；", ". ", "; "])
def test_evidence_and_previews_stay_with_their_claim(tmp_path, boundary):
    report = tmp_path / "comparison.md"
    report.write_text(
        f"导出更快 [E4]{boundary}用户更喜欢 B{boundary}维护记录 [D2]\n"
        f"未实测，不能说更强 [E1]{boundary}渲染更好 [E3]\n",
        encoding="utf-8",
    )

    result = subprocess.run([sys.executable, str(SCAN), str(tmp_path)],
                            capture_output=True, encoding="utf-8")

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        f"comparison.md:1\t[[E4]]\t导出更快 [E4]{boundary.rstrip()}",
        f"comparison.md:1\t[无标注]\t用户更喜欢 B{boundary.rstrip()}",
        "comparison.md:2\t[[E3]]\t渲染更好 [E3]",
    ]
    assert "3 条强结论" in result.stderr
