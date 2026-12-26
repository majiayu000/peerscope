"""Local media sources are filenames; the browser consumes URLs."""
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import url2pathname

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


@pytest.mark.parametrize("copy", [False, True], ids=["in-place", "copied"])
def test_viewer_urls_resolve_the_exact_local_media(tmp_path, copy):
    assets = [
        ("before#2.mp4", b"input"),
        ("result%20v2.png", b"percent variant"),
        ("result v2.png", b"space variant"),
    ]
    remote = "https://example.invalid/clip.mp4?rev=2#t=1"
    for name, payload in assets:
        (tmp_path / name).write_bytes(payload)
    sample = {"id": "scene", "input": {"src": assets[0][0]},
              "variants": [{"name": n, "src": n} for n in [assets[1][0], assets[2][0], remote, "absent#1.png"]]}
    manifest = tmp_path / "report.json"
    manifest.write_text(json.dumps({"samples": [sample]}), encoding="utf-8")
    original = manifest.read_bytes()

    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)] + (["--copy-media"] if copy else []),
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["missing_media"] == ["absent#1.png"]
    assert manifest.read_bytes() == original
    page = tmp_path / "report.html"
    data = re.search(r'<script type="application/json" id="data">(.*?)</script>', page.read_text(encoding="utf-8"), re.S)
    saved = json.loads(data[1])["samples"][0]
    items = [saved["input"], *saved["variants"]]
    for item, (name, payload) in zip(items, assets):
        url = urlsplit(urljoin(page.as_uri(), item["src"]))
        assert not url.query and not url.fragment
        target = Path(url2pathname(url.path))
        expected_dir = tmp_path / "report_assets" / "scene" if copy else tmp_path
        assert target == expected_dir / name
        assert target.read_bytes() == payload
    assert items[-2]["src"] == remote
    assert items[-1]["src"] == "absent#1.png" and items[-1]["missing"] is True
