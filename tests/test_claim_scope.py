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


def test_long_line_preview_keeps_the_claim_visible(tmp_path):
    report = tmp_path / "report.md"
    report.write_text("优势 [E1]\n" + "铺垫" * 80 + "更快 [D2]" + "说明" * 80 + "\n",
                      encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert lines[0] == "report.md:1\t[[E1]]\t优势 [E1]"
    location, tags, preview = lines[1].split("\t")
    assert (location, tags) == ("report.md:2", "[[D2]]")
    assert preview.startswith("…")
    assert "更快 [D2]" in preview
    assert len(preview) <= 140


def test_claim_scanner_ignores_fenced_examples_and_keeps_prose_locations(tmp_path):
    report = tmp_path / "report.md"
    report.write_text(
        "更快 [E1]\n"
        "````text\n领先 [E2]\n```\n已修复 [E3]\n````\n"
        "优势 [D1]\n"
        "~~~text\n更好 [D2]\n~~~\n"
        "更强 [E4]\n",
        encoding="utf-8",
    )
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert [line.split("\t", 1)[0] for line in result.stdout.splitlines()] == [
        "report.md:1", "report.md:7", "report.md:11"
    ]
    assert "3 条强结论" in result.stderr


@pytest.mark.parametrize(("body", "visible"), [
    ("> 优势 [D1]\n> ````text\n> ```\n> 更快 [D2]\n> ````\n> 更好 [D3]\n", [1, 6]),
    ("> > ~~~\n> > 更快 [D2]\n> 优势 [D1]\n更好 [D3]\n", [3, 4]),
    ("> ~~~\n> > ~~~\n> 更快 [D2]\n> ~~~\n更好 [D3]\n", [5]),
    ("```\n> ```\n更快 [D2]\n```\n更好 [D3]\n", [5]),
    ("> ```\n> 更快 [D2]\n~~~\n优势 [D1]\n~~~\n更好 [D3]\n", [6]),
])
def test_claim_scanner_respects_blockquote_fence_boundaries(tmp_path, body, visible):
    (tmp_path / "report.md").write_text(body, encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert [line.split("\t", 1)[0] for line in result.stdout.splitlines()] == [
        f"report.md:{n}" for n in visible
    ]


def test_claim_scanner_reads_utf8_report_under_ascii_locale(tmp_path):
    import os

    (tmp_path / "report.md").write_text("摘要\n更快 [E1]\n", encoding="utf-8")
    env = dict(os.environ, LC_ALL="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0",
               PYTHONIOENCODING="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                            capture_output=True, encoding="utf-8", env=env)
    assert result.returncode == 0, result.stderr
    assert result.stdout == "report.md:2\t[[E1]]\t更快 [E1]\n"
    assert "1 条强结论" in result.stderr


def test_claim_scanner_skips_markdown_named_directories(tmp_path):
    nested = tmp_path / "notes.md"
    nested.mkdir()
    (nested / "comparison.md").write_text("更快 [E1]\n", encoding="utf-8")

    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                            capture_output=True, text=True)

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        f"{Path('notes.md/comparison.md')}:1\t[[E1]]\t更快 [E1]"
    ]
    assert "1 条强结论" in result.stderr


@pytest.mark.parametrize("boundary", ["。", "；", "！", "？", ". ", "; ", "! ", "? "])
def test_unrelated_negation_does_not_hide_asserted_claims(tmp_path, boundary):
    report = tmp_path / "report.md"
    report.write_text(
        f"未实测，不能说领先{boundary}导出更快 [E1]\n"
        f"导出更快 [E1]{boundary}没有证据表明导入更快\n"
        f"未实测，不能说领先{boundary}没有证据表明导入更快\n"
        "未实测 v1.2 的导出是否更快\n",
        encoding="utf-8",
    )
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert [line.split("\t", 2)[:2] for line in result.stdout.splitlines()] == [
        ["report.md:1", "[[E1]]"], ["report.md:2", "[[E1]]"],
    ]
    assert "2 条强结论" in result.stderr


def test_mixed_sentence_preview_centres_on_the_asserted_claim(tmp_path):
    report = tmp_path / "report.md"
    report.write_text("没有证据表明 A 领先。" + "背景" * 90 + "B 导出更快 [E1]\n",
                      encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    location, tags, preview = result.stdout.rstrip("\n").split("\t")
    assert (location, tags) == ("report.md:1", "[[E1]]")
    assert preview.startswith("…") and "B 导出更快 [E1]" in preview
    assert len(preview) <= 140
