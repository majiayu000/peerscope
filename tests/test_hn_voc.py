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
title = 'caf\\u00e9 \\u4e2d\\u6587'
hit = {"objectID": "1", "title": title, "points": 1}
thread = {"title": title, "children": [{"id": 2, "text": title}]}
urllib.request.urlopen = lambda *_a, **_kw: io.StringIO(
    json.dumps({"hits": [hit]} if mode == "search" else thread)
)
sys.argv = [script, mode, dest, "1", "2"]
runpy.run_path(script, run_name="__main__")
"""
    env = dict(os.environ, LC_ALL="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0")
    archives = {}
    for encoding in ("utf-8", "ascii", "cp1252"):
        for mode, dest, outputs in (
            ("search", tmp_path / f"search-{encoding}.json", [
                tmp_path / f"search-{encoding}.json",
            ]),
            ("thread", tmp_path / f"threads-{encoding}", [
                tmp_path / f"threads-{encoding}/hn_1.json",
                tmp_path / f"threads-{encoding}/hn_2.json",
            ]),
        ):
            result = subprocess.run(
                [sys.executable, "-c", script, str(SCRIPT), mode, str(dest)],
                env=dict(env, PYTHONIOENCODING=f"{encoding}:strict"),
                capture_output=True, check=False,
            )
            assert result.returncode == 0, result.stderr.decode(encoding)
            for output in outputs:
                assert "café 中文" in output.read_text(encoding="utf-8")
            serialized = [output.read_bytes() for output in outputs]
            if encoding == "utf-8":
                archives[mode] = serialized
            else:
                assert serialized == archives[mode]
            expected = "café 中文".encode(encoding, "backslashreplace")
            assert result.stdout.count(expected) == (2 if mode == "search" else 4)
            assert b"https://news.ycombinator.com/item?id=1" in result.stdout
            if mode == "thread":
                assert b"## https://news.ycombinator.com/item?id=2" in result.stdout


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


def test_thread_keeps_text_only_when_link_attributes_contain_angle_brackets(tmp_path, monkeypatch, capsys):
    import pytest

    thread = {"title": "Synthetic", "children": [
        {"id": 2, "author": "viewer", "text": 'Compare <a href="https://example.test/?q=a>b">the chart</a> &amp; baseline.'},
        {"id": 3, "author": "viewer", "text": "Use <a href='https://example.test/?q=a>b'>this</a> &lt; 2."},
        {"id": 4, "author": "viewer", "text": "Normal <b>bold</b> and &amp;lt;."},
    ]}
    monkeypatch.setattr(urllib.request, "urlopen", lambda *_a, **_kw: io.StringIO(json.dumps(thread)))
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "thread", str(tmp_path), "1"])
    with pytest.raises(SystemExit) as result:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    assert result.value.code == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[1].endswith("viewer: Compare the chart & baseline.")
    assert lines[2].endswith("viewer: Use this < 2.")
    assert lines[3].endswith("viewer: Normal bold and &lt;.")
    assert json.loads((tmp_path / "hn_1.json").read_text(encoding="utf-8")) == thread


def test_thread_keeps_inline_quote_text_and_block_boundaries(tmp_path, monkeypatch, capsys):
    import pytest

    markup = ("v<i>2</i>.1 fixes <a href='https://example.invalid'>C++</a>."
              "<p>Use <code>pkg</code>/cli.<br/>Check co<!-- note -->st.</p>"
              "<pre><code>a &amp; b</code></pre>Done.")
    thread = {"title": "Synthetic", "children": [{"id": 2, "author": "fixture", "text": markup}]}
    monkeypatch.setattr(urllib.request, "urlopen", lambda *_a, **_kw: io.StringIO(json.dumps(thread)))
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "thread", str(tmp_path), "1"])
    with pytest.raises(SystemExit) as result:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    assert result.value.code == 0
    assert capsys.readouterr().out.splitlines()[1] == (
        "https://news.ycombinator.com/item?id=2 d0 fixture: "
        "v2.1 fixes C++. Use pkg/cli. Check cost. a & b Done."
    )
    assert json.loads((tmp_path / "hn_1.json").read_text(encoding="utf-8")) == thread


def test_thread_export_does_not_retain_unprinted_comment_text(tmp_path, monkeypatch, capsys):
    import tracemalloc

    # The entire fetched tree is already in memory; measure the extra memory
    # used by the real thread export/summary, including the output file.
    text = "café " * 160
    nested = [{"id": i, "text": text, "children": []} for i in range(10, 1210)]
    thread = {"title": "Synthetic thread", "children": [
        {"id": 2, "text": "root", "children": [
            {"id": 3, "text": "reply", "children": nested},
        ]},
        {"id": 4, "text": "<!-- invisible -->", "children": None},
    ]}
    ns = runpy.run_path(str(SCRIPT))
    main = ns["main"]
    monkeypatch.setitem(main.__globals__, "get", lambda *_a, **_kw: thread)
    # Establish expected serialization before tracing, and keep it outside
    # the measured operation so the comparison doesn't hide allocations.
    expected = json.dumps(thread, ensure_ascii=False).encode("utf-8")
    tracemalloc.start()
    try:
        assert main(["thread", str(tmp_path), "1"]) == 0
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert (tmp_path / "hn_1.json").read_bytes() == expected
    lines = capsys.readouterr().out.splitlines()
    assert lines == [
        "## https://news.ycombinator.com/item?id=1 Synthetic thread (1202 comments)",
        "https://news.ycombinator.com/item?id=2 d0 None: root",
        "https://news.ycombinator.com/item?id=3 d1 None: reply",
    ]
    # Peak extra allocation should be below half of the serialized payload:
    # an entire extra encoded copy or all omitted rows would exceed this.
    assert peak < len(expected) // 2, (peak, len(expected))
