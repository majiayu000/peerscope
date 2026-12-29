import json
import os
import pathlib
import re
import subprocess
import sys


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


def build(tmp_path, paths):
    sample = {"id": "s1", "title": "Comparison", "input": {"src": paths[0]},
              "variants": [{"name": str(i), "src": p} for i, p in enumerate(paths[1:])]}
    manifest = tmp_path / "report.json"
    manifest.write_text(json.dumps({"samples": [sample]}))
    before = manifest.read_bytes()
    out = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path), "--copy-media"],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert manifest.read_bytes() == before
    page = (tmp_path / "report.html").read_text()
    data = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', page)[1])
    saved = data["samples"][0]
    return [tmp_path / item["src"] for item in [saved["input"], *saved["variants"]]]


def test_same_filename_different_variants_keep_their_own_bytes(tmp_path):
    paths = ["input/result.png", "a/result.png", "b/result.png", "b/result-2.png"]
    markers = [b"input", b"first", b"other", b"extra"]
    for path, marker in zip(paths, markers):
        (tmp_path / path).parent.mkdir(exist_ok=True)
        (tmp_path / path).write_bytes(marker)
    copied = build(tmp_path, paths)
    assert [p.read_bytes() for p in copied] == markers
    assert all(p.parent == tmp_path / "report_assets/s1" for p in copied)
    assert build(tmp_path, paths) == copied
    assert len(list(copied[0].parent.iterdir())) == len(paths)


def test_rebuild_never_reuses_a_stale_result(tmp_path):
    src = tmp_path / "result.png"
    src.write_bytes(b"older")
    old, = build(tmp_path, [src.name])
    src.write_bytes(b"newer")
    # Metadata can stay identical when an asset is replaced; only the bytes changed.
    copied = old.stat()
    os.utime(src, ns=(copied.st_atime_ns, copied.st_mtime_ns))
    new, = build(tmp_path, [src.name])
    assert new.read_bytes() == b"newer"
    assert old.read_bytes() == b"older"


def test_repeated_source_shares_the_original_copy(tmp_path):
    (tmp_path / "result.png").write_bytes(b"same")
    copied = build(tmp_path, ["result.png", "result.png"])
    assert copied == [tmp_path / "report_assets/s1/result.png"] * 2
