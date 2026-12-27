"""Exercise numeric load identity through the user-facing benchmark summary."""
import json
import pathlib
import subprocess
import sys

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/bench_summary.py"


def summarize(raw, *entries):
    for i, (product, load, latency, round_id) in enumerate(entries):
        row = {"product": product, "scenario": "batch", "load": load, "round": round_id,
               "concurrency": 1, "samples_ms": [latency]}
        (raw / f"{i}.json").write_text(json.dumps(row), encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPT), str(raw), "--baseline", "base"],
                          capture_output=True, text=True)


@pytest.mark.parametrize("base,peer", [(64, 64.0), (64.0, 64), (0, -0.0)])
def test_equivalent_numeric_loads_get_a_baseline(tmp_path, base, peer):
    result = summarize(tmp_path, ("base", base, 10, 1), ("other", peer, 20, 1))
    assert result.returncode == 0, result.stderr
    row = next(line for line in result.stdout.splitlines() if "| other |" in line)
    assert row.endswith("| 2.00x |")


def test_equivalent_load_cannot_bypass_duplicate_round_check(tmp_path):
    result = summarize(tmp_path, ("base", 64, 10, 1), ("base", 64.0, 20, 1))
    assert result.returncode == 1
    assert not result.stdout
    assert "duplicate benchmark round" in result.stderr


def test_different_loads_and_literal_labels_are_not_normalized(tmp_path):
    result = summarize(tmp_path, ("base", 64, 10, 1), ("other", 64.5, 20, 1),
                       ("other", "064", 30, 1))
    assert result.returncode == 0, result.stderr
    rows = [line for line in result.stdout.splitlines() if "| other |" in line]
    assert len(rows) == 2
    assert all(row.endswith("| - |") for row in rows)
    assert any("| 064 |" in row for row in rows)


@pytest.mark.parametrize("label", ["64", "64.0"])
def test_named_load_is_not_inferred_to_be_a_quantity(tmp_path, label):
    result = summarize(tmp_path, ("base", 64.0, 10, 1), ("other", label, 20, 1))
    assert result.returncode == 0, result.stderr
    row = next(line for line in result.stdout.splitlines() if "| other |" in line)
    assert row.endswith("| - |")


def test_large_float_does_not_match_a_rounded_integer_id(tmp_path):
    rounded = int(1e23)
    result = summarize(tmp_path, ("base", rounded, 10, 1), ("other", 1e23, 20, 1))
    assert result.returncode == 0, result.stderr
    row = next(line for line in result.stdout.splitlines() if "| other |" in line)
    assert row.endswith("| - |")


def test_fraction_that_rounds_to_an_integer_cannot_match_it(tmp_path):
    base = {"product": "base", "scenario": "batch", "load": 64, "concurrency": 1,
            "samples_ms": [10]}
    (tmp_path / "a.json").write_text(json.dumps(base), encoding="utf-8")
    peer = dict(base, product="other", samples_ms=[20])
    text = json.dumps(peer).replace('"load": 64', '"load": 64.00000000000000001')
    (tmp_path / "b.json").write_text(text, encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    row = next(line for line in result.stdout.splitlines() if "| other |" in line)
    assert "| 64.00000000000000001 |" in row and row.endswith("| - |")


@pytest.mark.parametrize("key", ['"load"', r'"lo\u0061d"'])
def test_nested_load_and_escaped_top_level_key_are_unambiguous(tmp_path, key):
    row = '{"meta":{"load":2.5},"scenario":"batch","product":"other","concurrency":1,'
    row += key + ':64.0,"samples_ms":[20]}'
    base = {"load": 64, "scenario": "batch", "product": "base", "concurrency": 1,
            "samples_ms": [10]}
    (tmp_path / "a.json").write_text(json.dumps(base), encoding="utf-8")
    (tmp_path / "b.json").write_text(row, encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    row = next(line for line in result.stdout.splitlines() if "| other |" in line)
    assert row.endswith("| 2.00x |")


@pytest.mark.parametrize("load", ["0e999999999999999999999999", "0e-999999999999999999999999",
                                  "1e-999999999999999999999999"])
def test_unrepresentable_decimal_load_reports_filename(tmp_path, load):
    record = '{"product":"base","scenario":"batch","concurrency":1,"load":' + load
    record += ',"samples_ms":[10]}'
    path = tmp_path / "bad.json"
    path.write_text(record, encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                            capture_output=True, text=True)
    assert result.returncode == 1
    assert not result.stdout
    assert "bad.json: load" in result.stderr
    assert "decimal" in result.stderr
    assert "Traceback" not in result.stderr


def test_unrepresentable_decimal_load_with_escaped_key_reports_filename(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(r'{"product":"base","scenario":"batch","concurrency":1,'
                    r'"lo\u0061d":0e999999999999999999999999,"samples_ms":[10]}',
                    encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                            capture_output=True, text=True)
    assert result.returncode == 1
    assert not result.stdout
    assert "bad.json: load" in result.stderr and "decimal" in result.stderr
    assert "Traceback" not in result.stderr
