"""Check prose around fenced examples through the report CLI."""
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "peerscope" / "scripts" / "check_report.py"


def check(tmp_path, text):
    report = tmp_path / "draft.md"
    report.write_text(text, encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPT), str(report)], capture_output=True, text=True)


@pytest.mark.parametrize(("opener", "inner", "closer"), [
    ("~~~~md", "~~~", "~~~~"),
    ("````md", "```", "````"),
    ("```", "```text", "  ```` "),
    ("  ~~~", "```", "~~~\t"),
])
def test_check_only_prose_after_fence(tmp_path, opener, inner, closer):
    result = check(tmp_path, f"{opener}\n{inner}\nHN 1234567\n{closer}\nHN 7654321\n")
    assert result.returncode == 1, result.stderr
    assert "draft.md:5\t" in result.stdout
    assert "1234567" not in result.stdout


def test_example_legend_does_not_excuse_unexplained_codes(tmp_path):
    result = check(tmp_path, "```\n图例\n```\n评级 E3\n")
    assert result.returncode == 1 and "draft.md:4\t" in result.stdout


def test_real_legend_and_unclosed_fence(tmp_path):
    result = check(tmp_path, "评级 E3\n图例：E3\n~~~\nHN 1234567\n")
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("signature", ["", "\ufeff"])
def test_utf8_signature_does_not_hide_initial_fence(tmp_path, signature):
    result = check(tmp_path, signature + '~~~text\nHN 1234567\n~~~\nHN 7654321\n')
    assert result.returncode == 1, result.stderr
    assert "draft.md:4\t" in result.stdout
    assert "1234567" not in result.stdout
