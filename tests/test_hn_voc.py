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


def test_hn_exports_keep_unicode_under_ascii_locale(tmp_path):
    import os
    import subprocess

    script = """
import io, json, runpy, sys, urllib.request
script, mode, dest = sys.argv[1:]
title = 'caf\\u00e9'
hit = {"objectID": "1", "title": title, "points": 1}
thread = {"title": title, "children": [{"id": 2, "text": title}]}
urllib.request.urlopen = lambda *_a, **_kw: io.StringIO(
    json.dumps({"hits": [hit]} if mode == "search" else thread)
)
sys.argv = [script, mode, dest, "1"]
runpy.run_path(script, run_name="__main__")
"""
    env = dict(os.environ, LC_ALL="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0",
               PYTHONIOENCODING="utf-8")
    for mode, dest, output in (
        ("search", tmp_path / "search.json", tmp_path / "search.json"),
        ("thread", tmp_path / "threads", tmp_path / "threads/hn_1.json"),
    ):
        result = subprocess.run(
            [sys.executable, "-c", script, str(SCRIPT), mode, str(dest)],
            env=env, capture_output=True, check=False,
        )
        assert result.returncode == 0, result.stderr.decode()
        assert "café" in output.read_text(encoding="utf-8")
        assert "café" in result.stdout.decode("utf-8")


def test_thread_retains_comments_with_null_children(tmp_path, monkeypatch, capsys):
    import pytest

    thread = {"title": "Synthetic", "children": [
        {"id": 2, "text": "first", "children": None},
        {"id": 3, "text": "second", "children": [
            {"id": 4, "text": "nested", "children": []},
        ]},
    ]}
    monkeypatch.setattr(urllib.request, "urlopen", lambda *_a, **_kw: io.StringIO(json.dumps(thread)))
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "thread", str(tmp_path), "1"])
    with pytest.raises(SystemExit) as result:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    assert result.value.code == 0
    lines = capsys.readouterr().out.splitlines()
    assert "(3 comments)" in lines[0]
    assert [line.split()[1] for line in lines[1:]] == ["d0", "d0", "d1"]
    assert json.loads((tmp_path / "hn_1.json").read_text(encoding="utf-8")) == thread


def test_search_distinguishes_unknown_comment_counts_from_zero(tmp_path, monkeypatch, capsys):
    import pytest

    hits = [
        {"objectID": "1", "title": "Unknown comments", "points": 1},
        {"objectID": "2", "title": "Null comments", "points": 2, "num_comments": None},
        {"objectID": "3", "title": "No comments", "points": 3, "num_comments": 0},
        {"objectID": "4", "title": "Known comments", "points": 4, "num_comments": 12},
    ]
    monkeypatch.setattr(urllib.request, "urlopen", lambda *_a, **_kw: io.StringIO(json.dumps({"hits": hits})))
    dest = tmp_path / "comments.json"
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "search", str(dest), "fixture"])
    with pytest.raises(SystemExit) as result:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    assert result.value.code == 0
    rows = json.loads(dest.read_text(encoding="utf-8"))["fixture"]
    assert [row["num_comments"] for row in rows] == [None, None, 0, 12]
    lines = capsys.readouterr().out.splitlines()
    assert [line.split()[2] for line in lines] == ["N/A", "N/A", "0", "12"]
    assert [line.split()[1] for line in lines] == ["1", "2", "3", "4"]
    assert all(f"https://news.ycombinator.com/item?id={i}" in line for i, line in enumerate(lines, 1))


def test_thread_keeps_only_preview_rows_in_memory(tmp_path, monkeypatch, capsys):
    import weakref

    thread = {"title": "Synthetic", "children": [
        {"id": 2, "text": "first", "author": "a", "children": [
            {"id": 3, "text": "second", "author": "b", "children": [
                {"id": n, "text": "deeper comment", "author": "c"}
                for n in range(4, 204)
            ]},
        ]},
    ]}
    module = runpy.run_path(str(SCRIPT))
    globals_ = module["main"].__globals__
    original_flatten = globals_["flatten"]

    class ObservedText(str):
        pass

    live = weakref.WeakSet()
    max_live = 0

    def observe(node):
        nonlocal max_live
        for cid, depth, author, text in original_flatten(node):
            # Unique identities prevent equal strings collapsing in the set.
            observed = ObservedText(f"{cid}: {text}")
            if depth > 1:
                live.add(observed)
                max_live = max(max_live, len(live))
            yield cid, depth, author, observed

    monkeypatch.setitem(globals_, "get", lambda _url: thread)
    # Wrap only the outer traversal; recursive calls must use the original.
    def instrumented(node, *args):
        return original_flatten(node, *args) if args else observe(node)

    monkeypatch.setitem(globals_, "flatten", instrumented)
    assert module["main"](["thread", str(tmp_path), "1"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert "(202 comments)" in lines[0]
    assert [line.split()[1] for line in lines[1:]] == ["d0", "d1"]
    assert json.loads((tmp_path / "hn_1.json").read_text(encoding="utf-8")) == thread
    assert max_live <= 2
