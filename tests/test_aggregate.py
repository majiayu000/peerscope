"""Exercise the documented desktop scoring command with synthetic judge data."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "evals" / "aggregate.py"


def run_eval(tmp_path, labels, x, y):
    (tmp_path / "blind-key.json").write_text(json.dumps({"demo": labels}))
    (tmp_path / "grade-demo.json").write_text(json.dumps({"X": x, "Y": y}))
    return subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], capture_output=True, text=True)


@pytest.mark.parametrize("labels", [
    {"with": "Y", "without": "X"},
    {"A(with_skill)": "Y", "B(without_skill)": "X"},
])
def test_unblind_preserves_scores_and_legacy_keys(tmp_path, labels):
    x = {"grades": {"first": {"pass": False}, "next": {"pass": True}}, "useful": 1}
    y = {"grades": {"next": {"pass": True}, "first": {"pass": True}}, "useful": 5}
    result = run_eval(tmp_path, labels, x, y)
    assert result.returncode == 0, result.stderr
    summary = json.loads((tmp_path / "summary.json").read_text())
    assert summary["totals"] == {"with": [2, 2, 5, 1], "without": [1, 2, 1, 1]}
    assert summary["rows"][1][-1] == "first"


@pytest.mark.parametrize("problem", [
    "same-arm", "different-rubric", "empty-grades", "string-false", "missing-score",
    "boolean-score", "excess-score",
])
def test_invalid_pair_cannot_replace_summary(tmp_path, problem):
    labels = {"with": "X", "without": "Y"}
    x = {"grades": {"first": {"pass": False}}, "useful": 3}
    y = {"grades": {"first": {"pass": True}}, "useful": 4}
    if problem == "same-arm":
        labels["without"] = "X"
    elif problem == "different-rubric":
        y["grades"] = {"other": {"pass": True}}
    elif problem == "empty-grades":
        x["grades"] = y["grades"] = {}
    elif problem == "string-false":
        y["grades"]["first"]["pass"] = "false"
    elif problem == "missing-score":
        del y["useful"]
    elif problem == "boolean-score":
        y["useful"] = True
    else:
        y["useful"] = 6
    summary = tmp_path / "summary.json"
    summary.write_text("previous")
    result = run_eval(tmp_path, labels, x, y)
    assert result.returncode != 0
    assert "demo" in result.stderr and "Traceback" not in result.stderr
    assert not result.stdout
    assert summary.read_text() == "previous"


def test_empty_run_is_not_a_score(tmp_path):
    (tmp_path / "blind-key.json").write_text("{}")
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], capture_output=True, text=True)
    assert result.returncode != 0 and "blind-key.json" in result.stderr
    assert "Traceback" not in result.stderr and not result.stdout
    assert not (tmp_path / "summary.json").exists()


@pytest.mark.parametrize("filename, duplicate", [
    ("blind-key.json", "demo"),
    ("grade-demo.json", "pass"),
])
def test_duplicate_json_key_cannot_replace_summary(tmp_path, filename, duplicate):
    labels = '{"with":"X","without":"Y"}'
    key = '{"demo":' + labels + '}'
    mark = '{"grades":{"first":{"pass":false}},"useful":3}'
    grades = '{"X":' + mark + ',"Y":' + mark + '}'
    if filename == "blind-key.json":
        key = '{"demo":' + labels + ',"demo":' + labels + '}'
    else:
        grades = grades.replace('"pass":false', '"pass":false,"pass":true', 1)
    (tmp_path / "blind-key.json").write_text(key)
    (tmp_path / "grade-demo.json").write_text(grades)
    summary = tmp_path / "summary.json"
    summary.write_text("previous")

    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                            capture_output=True, text=True)

    assert result.returncode != 0
    assert f"{filename}: duplicate JSON key {duplicate!r}" in result.stderr
    assert "Traceback" not in result.stderr and not result.stdout
    assert summary.read_text() == "previous"


@pytest.mark.parametrize("filename", ["blind-key.json", "grade-demo.json"])
def test_malformed_eval_json_reports_filename_without_replacing_summary(tmp_path, filename):
    (tmp_path / "blind-key.json").write_text('{"demo":{"with":"X","without":"Y"}}')
    (tmp_path / "grade-demo.json").write_text("{}")
    (tmp_path / filename).write_text("{\ninvalid\n}")
    summary = tmp_path / "summary.json"
    summary.write_text("previous")

    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], capture_output=True, text=True)

    assert result.returncode != 0
    assert filename in result.stderr and "line 2" in result.stderr
    assert "Traceback" not in result.stderr
    assert not result.stdout
    assert summary.read_text() == "previous"


@pytest.mark.parametrize("filename", ["blind-key.json", "grade-second.json"])
def test_missing_eval_input_does_not_publish_partial_scores(tmp_path, filename):
    key = {
        "first": {"with": "X", "without": "Y"},
        "second": {"with": "Y", "without": "X"},
    }
    mark = {"grades": {"initial": {"pass": True}}, "useful": 3}
    if filename != "blind-key.json":
        (tmp_path / "blind-key.json").write_text(json.dumps(key), encoding="utf-8")
    (tmp_path / "grade-first.json").write_text(json.dumps({"X": mark, "Y": mark}), encoding="utf-8")
    summary = tmp_path / "summary.json"
    summary.write_text("previous", encoding="utf-8")

    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], capture_output=True, text=True)

    assert result.returncode != 0
    assert result.stderr.strip() == f"{filename}: missing evaluation input"
    assert not result.stdout
    assert summary.read_text(encoding="utf-8") == "previous"


@pytest.mark.parametrize("literal_input", [True, False])
def test_eval_files_are_utf8_independent_of_locale(tmp_path, literal_input):
    key = {"demo": {"with": "X", "without": "Y"}}
    x = {"grades": {"résumé": {"pass": False}}, "useful": 3}
    y = {"grades": {"résumé": {"pass": True}}, "useful": 5}
    (tmp_path / "blind-key.json").write_text(json.dumps(key), encoding="utf-8")
    (tmp_path / "grade-demo.json").write_text(
        json.dumps({"X": x, "Y": y}, ensure_ascii=not literal_input), encoding="utf-8"
    )
    env = dict(os.environ, LC_ALL="C", PYTHONCOERCECLOCALE="0",
               PYTHONUTF8="0", PYTHONIOENCODING="utf-8")
    args = [sys.executable, str(SCRIPT), str(tmp_path)]
    control = subprocess.run(args, capture_output=True, env=dict(env, PYTHONUTF8="1"))
    assert control.returncode == 0, control.stderr
    expected = (tmp_path / "summary.json").read_bytes()
    result = subprocess.run(args, capture_output=True, env=env)
    assert result.returncode == 0, result.stderr
    assert result.stdout == control.stdout
    assert (tmp_path / "summary.json").read_bytes() == expected
    assert "résumé" in expected.decode("utf-8")


@pytest.mark.parametrize("bad_file", ["blind-key.json", "grade-demo.json"])
def test_invalid_utf8_names_the_input_without_replacing_summary(tmp_path, bad_file):
    (tmp_path / "blind-key.json").write_text('{"demo":{"with":"X","without":"Y"}}',
                                            encoding="utf-8")
    (tmp_path / bad_file).write_bytes(b'{"bad":"\xff"}')
    summary = tmp_path / "summary.json"
    summary.write_text("previous", encoding="utf-8")

    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                            capture_output=True, text=True)
    assert result.returncode == 1
    assert result.stderr.strip() == f"{bad_file}: expected UTF-8 JSON"
    assert not result.stdout
    assert summary.read_text(encoding="utf-8") == "previous"


@pytest.mark.parametrize("labels", [
    {"with": "X", "without": "Y", "A(with_skill)": "Y"},
    {"with": "X", "without": "Y", "B(without_skill)": "X"},
    {"with": "X", "without": "Y", "A(with_skill)": "Y", "B(without_skill)": "X"},
    {"with": "X", "without": "Y", "A(with_skill)": None},
])
def test_conflicting_blind_aliases_cannot_replace_summary(tmp_path, labels):
    x = {"grades": {"first": {"pass": False}}, "useful": 1}
    y = {"grades": {"first": {"pass": True}}, "useful": 5}
    summary = tmp_path / "summary.json"
    summary.write_text("previous", encoding="utf-8")

    result = run_eval(tmp_path, labels, x, y)

    assert result.returncode != 0
    assert "demo" in result.stderr and "conflicting blind labels" in result.stderr
    assert "Traceback" not in result.stderr and not result.stdout
    assert summary.read_text(encoding="utf-8") == "previous"


@pytest.mark.parametrize("labels", [
    {"with": "Y", "without": "X", "A(with_skill)": "Y", "B(without_skill)": "X"},
    {"with": "Y", "B(without_skill)": "X"},
    {"A(with_skill)": "Y", "without": "X"},
])
def test_consistent_and_mixed_aliases_preserve_scores(tmp_path, labels):
    x = {"grades": {"first": {"pass": False}}, "useful": 1}
    y = {"grades": {"first": {"pass": True}}, "useful": 5}
    result = run_eval(tmp_path, labels, x, y)
    assert result.returncode == 0, result.stderr
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert summary["totals"] == {"with": [1, 1, 5, 1], "without": [0, 1, 1, 1]}


@pytest.mark.parametrize("case,grader,expected_case,expected_grader", [
    ("a|b", "p|q", r"a\|b", r"p\|q"),
    ("demo", "one\r\ntwo\nthree\rfour", "demo", "one two three four"),
    ("demo", "a\\|b\\\\|c", "demo", r"a\\\|b\\\\\|c"),
    ("普通", "résumé", "普通", "résumé"),
])
def test_eval_markdown_keeps_identifiers_in_their_cells(tmp_path, case, grader,
                                                       expected_case, expected_grader):
    labels = {case: {"with": "X", "without": "Y"}}
    x = {"grades": {grader: {"pass": False}}, "useful": 3}
    y = {"grades": {grader: {"pass": True}}, "useful": 4}
    (tmp_path / "blind-key.json").write_text(json.dumps(labels), encoding="utf-8")
    (tmp_path / f"grade-{case}.json").write_text(json.dumps({"X": x, "Y": y}),
                                               encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    table = [line for line in result.stdout.splitlines() if line.startswith("|")]
    assert table[2:] == [
        f"| {expected_case} | with | 0/1 | 3 | {expected_grader} |",
        f"| {expected_case} | without | 1/1 | 4 | — |",
    ]
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert summary["rows"][0] == [case, "with", "0/1", 3, grader]
    assert summary["rows"][1] == [case, "without", "1/1", 4, "—"]
    assert summary["totals"] == {"with": [0, 1, 3, 1], "without": [1, 1, 4, 1]}


@pytest.mark.parametrize("filename", ["blind-key.json", "grade-demo.json"])
def test_directory_eval_input_reports_filename_without_replacing_summary(tmp_path, filename):
    key = {"demo": {"with": "X", "without": "Y"}}
    mark = {"grades": {"first": {"pass": True}}, "useful": 3}
    inputs = {"blind-key.json": key, "grade-demo.json": {"X": mark, "Y": mark}}
    for name, data in inputs.items():
        path = tmp_path / name
        if name == filename:
            path.mkdir()
        else:
            path.write_text(json.dumps(data), encoding="utf-8")
    summary = tmp_path / "summary.json"
    summary.write_text("previous", encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                            capture_output=True, text=True)
    assert result.returncode == 1
    assert result.stderr.strip() == f"{filename}: expected an evaluation file, got a directory"
    assert not result.stdout
    assert summary.read_text(encoding="utf-8") == "previous"


def test_eval_run_path_that_is_a_file_reports_input_error(tmp_path):
    path = tmp_path / "not-a-run"
    path.write_text("previous", encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(path)],
                            capture_output=True, text=True)
    assert result.returncode == 1
    assert result.stderr.strip() == "blind-key.json: evaluation input parent is not a directory"
    assert not result.stdout
    assert path.read_text(encoding="utf-8") == "previous"


@pytest.mark.parametrize("encoding", ["ascii:strict", "cp1252:strict"])
def test_eval_stdout_is_utf8_markdown(tmp_path, encoding):
    key = {"demo": {"with": "X", "without": "Y"}}
    grader = "`café|星`"
    x = {"grades": {grader: {"pass": True}}, "useful": 4}
    y = {"grades": {grader: {"pass": False}}, "useful": 3}
    (tmp_path / "blind-key.json").write_text(json.dumps(key), encoding="utf-8")
    (tmp_path / "grade-demo.json").write_text(
        json.dumps({"X": x, "Y": y}), encoding="utf-8"
    )
    args = [sys.executable, str(SCRIPT), str(tmp_path)]
    env = dict(os.environ, LC_ALL="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0")
    control = subprocess.run(args, env=dict(env, PYTHONIOENCODING="utf-8"),
                             capture_output=True)
    assert control.returncode == 0, control.stderr
    expected_summary = (tmp_path / "summary.json").read_bytes()
    result = subprocess.run(args, env=dict(env, PYTHONIOENCODING=encoding),
                            capture_output=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout == control.stdout
    assert result.stdout.decode("utf-8").splitlines()[2:4] == [
        "| demo | with | 1/1 | 4 | — |",
        r"| demo | without | 0/1 | 3 | `café\|星` |",
    ]
    assert (tmp_path / "summary.json").read_bytes() == expected_summary
    summary = json.loads(expected_summary)
    assert summary["totals"] == {"with": [1, 1, 4, 1], "without": [0, 1, 3, 1]}
    assert summary["rows"][1][-1] == grader


@pytest.mark.parametrize("signed", [
    ("blind-key.json",), ("grade-demo.json",), ("blind-key.json", "grade-demo.json"),
])
def test_optional_utf8_signature_preserves_markdown_and_summary(tmp_path, signed):
    labels = {"with": "Y", "without": "X"}
    x = {"grades": {"résumé": {"pass": False}}, "useful": 2}
    y = {"grades": {"résumé": {"pass": True}}, "useful": 4}
    baseline = run_eval(tmp_path, labels, x, y)
    assert baseline.returncode == 0, baseline.stderr
    summary = tmp_path / "summary.json"
    expected = summary.read_bytes()
    summary.unlink()
    for name in signed:
        path = tmp_path / name
        path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())

    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout == baseline.stdout
    assert summary.read_bytes() == expected


@pytest.mark.parametrize("name", ["", "  ", "\t", "\u3000"])
def test_unpinned_blank_grader_cannot_change_denominator(tmp_path, name):
    labels = {"with": "X", "without": "Y"}
    x = {"grades": {"cited": {"pass": False}, name: {"pass": True}}, "useful": 3}
    y = {"grades": {"cited": {"pass": True}, name: {"pass": False}}, "useful": 4}
    summary = tmp_path / "summary.json"
    summary.write_text("previous", encoding="utf-8")
    result = run_eval(tmp_path, labels, x, y)
    assert result.returncode == 1
    assert result.stderr.strip() == "demo: X grader IDs must not be blank"
    assert not result.stdout
    assert summary.read_text(encoding="utf-8") == "previous"
