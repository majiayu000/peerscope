import io
import json
import pathlib
import runpy
import sys
import urllib.request

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/hn_voc.py"


def test_search_preserves_unknown_points_without_losing_other_stories(tmp_path, monkeypatch, capsys):
    hits = [
        {"objectID": "1", "title": "Unscored", "num_comments": 5},
        {"objectID": "2", "title": "Explicit null", "points": None, "num_comments": 1},
        {"objectID": "3", "title": "Known zero", "points": 0, "num_comments": 0},
        {"objectID": "4", "title": "Known positive", "points": 42, "num_comments": 7},
    ]
    monkeypatch.setattr(urllib.request, "urlopen", lambda *_a, **_kw: io.StringIO(json.dumps({"hits": hits})))
    dest = tmp_path / "out.json"
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "search", str(dest), "fixture"])
    import pytest
    with pytest.raises(SystemExit) as result:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    assert result.value.code == 0
    assert [row["points"] for row in json.loads(dest.read_text())["fixture"]] == [None, None, 0, 42]
    lines = capsys.readouterr().out.splitlines()
    assert [line.split()[1] for line in lines] == ["N/A", "N/A", "0", "42"]
    assert all(f"https://news.ycombinator.com/item?id={i}" in line for i, line in enumerate(lines, 1))
