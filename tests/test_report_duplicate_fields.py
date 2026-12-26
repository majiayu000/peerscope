"""Detect ambiguous report JSON before replacing an existing report."""
import json
import subprocess
import sys
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


@pytest.mark.parametrize(("raw", "key"), [
    ('{"title":"First","title":"Second","samples":[{"id":"s"}]}', "title"),
    ('{"samples":[{"id":"old"}],"samples":[{"id":"s","input":{"src":"clip.png"}}]}', "samples"),
    (r'{"samples":[],"sampl\u0065s":[{"id":"s"}]}', "samples"),
    ('{"samples":[{"id":"old","id":"s","input":{"src":"clip.png"}}]}', "id"),
    ('{"samples":[{"id":"s","variants":[{"name":"A","name":"B","src":"clip.png"}]}]}', "name"),
    ('{"samples":[{"id":"s","input":{"src":"old.png","src":"clip.png"}}]}', "src"),
    ('{"samples":[{"id":"s","rank":{"A":1,"A":2}}]}', "A"),
    ('{"metrics_help":{"score":"First","score":"Second"},"samples":[{"id":"s"}]}', "score"),
])
@pytest.mark.parametrize("options", [(), ("--copy-media",)])
def test_duplicate_fields_fail_before_report_writes(tmp_path, raw, key, options):
    (tmp_path / "report.json").write_text(raw, encoding="utf-8")
    (tmp_path / "clip.png").write_bytes(b"synthetic fixture")
    out = tmp_path / "report.html"
    out.write_text("last good report", encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path), *options],
                            capture_output=True, text=True)
    assert result.returncode != 0
    assert f"duplicate JSON key {key!r}" in result.stderr
    assert "report.json" in result.stderr and "Traceback" not in result.stderr
    assert not result.stdout
    assert out.read_text(encoding="utf-8") == "last good report"
    assert not (tmp_path / "report_assets").exists()


def test_distinct_fields_and_reused_keys_in_separate_objects_still_work(tmp_path):
    raw = {"title": "Report", "Title": "case-distinct field",
           "samples": [{"id": "s1", "rank": {"A": 1, "a": 2}},
                       {"id": "s2", "rank": {"A": 2, "a": 1}}]}
    (tmp_path / "report.json").write_text(json.dumps(raw), encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["samples"] == 2
    page = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert '"Title": "case-distinct field"' in page
    assert '"rank": {"A": 1, "a": 2}' in page
    assert '"rank": {"A": 2, "a": 1}' in page
