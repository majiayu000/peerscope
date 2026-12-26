"""Validate the exact identifiers used by the viewer, share links and blind votes."""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


def render(root, samples, *args):
    (root / "report.json").write_text(json.dumps({"samples": samples}), encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPT), str(root), *args], capture_output=True, text=True)


@pytest.mark.parametrize("options", [(), ("--copy-media",)])
def test_duplicate_sample_ids_fail_before_writing(tmp_path, options):
    (tmp_path / "clip.png").write_bytes(b"synthetic")
    out = tmp_path / "report.html"
    out.write_text("last good report", encoding="utf-8")
    samples = [{"id": "scene-1", "title": title, "input": {"src": "clip.png"}}
               for title in ("First scene", "Another scene")]
    result = render(tmp_path, samples, *options)
    assert result.returncode != 0
    assert "samples[1].id duplicates samples[0].id" in result.stderr
    assert "scene-1" in result.stderr and "Traceback" not in result.stderr
    assert not result.stdout
    assert out.read_text(encoding="utf-8") == "last good report"
    assert not (tmp_path / "report_assets").exists()


@pytest.mark.parametrize("sample", [{}, {"id": None}, {"id": " "}, {"id": 7}])
def test_unaddressable_sample_id_is_rejected(tmp_path, sample):
    result = render(tmp_path, [sample])
    assert result.returncode != 0
    assert "samples[0].id must be a nonblank string" in result.stderr
    assert not (tmp_path / "report.html").exists()


def test_distinct_sample_ids_are_preserved_verbatim(tmp_path):
    ids = ["Scene-A", "scene-a", "夜景|1"]
    result = render(tmp_path, [{"id": sid} for sid in ids])
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["samples"] == len(ids)
    page = (tmp_path / "report.html").read_text(encoding="utf-8")
    data = re.search(r'<script type="application/json" id="data">(.*?)</script>', page, re.S)
    assert [s["id"] for s in json.loads(data[1])["samples"]] == ids
