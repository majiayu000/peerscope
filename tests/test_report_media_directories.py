"""Local directories are unavailable report media, in both CLI modes."""
import json
import pathlib
import re
import subprocess
import sys

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


@pytest.mark.parametrize("copy", [False, True], ids=["linked", "copied"])
def test_report_flags_non_file_media_without_losing_valid_samples(tmp_path, copy):
    (tmp_path / "directory.png").mkdir()
    (tmp_path / "valid.png").write_bytes(b"synthetic preview")
    remote = "https://example.invalid/remote.png"
    data = {"samples": [{
        "id": "sample",
        "title": "Media availability",
        "input": {"src": "directory.png"},
        "variants": [
            {"src": "valid.png", "name": "local"},
            {"src": "missing.png", "name": "absent"},
            {"src": remote, "name": "remote"},
        ],
    }]}
    manifest = tmp_path / "report.json"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    original = manifest.read_bytes()
    cmd = [sys.executable, str(SCRIPT), str(tmp_path)]
    if copy:
        cmd.append("--copy-media")
    out = subprocess.run(cmd, capture_output=True, text=True)

    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout)["missing_media"] == ["directory.png", "missing.png"]
    assert manifest.read_bytes() == original
    page = (tmp_path / "report.html").read_text(encoding="utf-8")
    embedded = re.search(r'<script type="application/json" id="data">(.*?)</script>', page)[1]
    sample = json.loads(embedded)["samples"][0]
    assert sample["input"] == {"src": "directory.png", "missing": True}
    valid, missing, external = sample["variants"]
    assert valid["src"] == ("report_assets/sample/valid.png" if copy else "valid.png")
    assert not valid.get("missing")
    assert (tmp_path / valid["src"]).read_bytes() == b"synthetic preview"
    assert missing == {"src": "missing.png", "name": "absent", "missing": True}
    assert external == {"src": remote, "name": "remote"}
