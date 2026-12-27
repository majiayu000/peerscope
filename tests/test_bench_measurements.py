"""Use offline benchmark CLI files; malformed measurements must not become claims."""
import json
import pathlib
import subprocess
import sys

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/bench_summary.py"


def call_summary(tmp_path, **change):
    row = {"product": "baseline", "scenario": "batch", "load": "normal",
           "concurrency": 1, "round": 1, "samples_ms": [0, 2], "rss_mb": 0}
    (tmp_path / "round.json").write_text(json.dumps(row | change), encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                          capture_output=True, text=True)


@pytest.mark.parametrize(("change", "field"), [
    ({"samples_ms": [1, -2]}, "samples_ms[1]"),
    ({"samples_ms": [float("nan")]}, "samples_ms[0]"),
    ({"samples_ms": [float("inf")]}, "samples_ms[0]"),
    ({"samples_ms": [True]}, "samples_ms[0]"),
    ({"rss_mb": -1}, "rss_mb"),
    ({"rss_mb": float("inf")}, "rss_mb"),
    ({"rss_mb": True}, "rss_mb"),
])
def test_unusable_measurements_do_not_become_report_rows(tmp_path, change, field):
    out = call_summary(tmp_path, **change)
    assert out.returncode == 1
    assert not out.stdout
    assert "round.json" in out.stderr and field in out.stderr
    assert "finite nonnegative" in out.stderr
    assert "Traceback" not in out.stderr


def test_zero_latency_and_memory_remain_numeric(tmp_path):
    out = call_summary(tmp_path)
    assert out.returncode == 0, out.stderr
    assert "| 2 | 1.00 | 1.90 | 1.98 | - | 0.0 | 0 | 1.00x |" in out.stdout


@pytest.mark.parametrize("errors", [-1, 0.5, True, "1.5", None])
def test_invalid_error_counts_do_not_become_rates(tmp_path, errors):
    out = call_summary(tmp_path, errors=errors)
    assert out.returncode == 1
    assert not out.stdout
    assert "round.json" in out.stderr and "errors" in out.stderr
    assert "nonnegative integer" in out.stderr
    assert "Traceback" not in out.stderr


@pytest.mark.parametrize("errors", [1, 1.0, "1"])
def test_integer_error_counts_preserve_the_rate(tmp_path, errors):
    out = call_summary(tmp_path, errors=errors)
    assert out.returncode == 0, out.stderr
    assert "| 33.3 |" in out.stdout


@pytest.mark.parametrize("value", [0, -1, True, 1.5, "many"])
def test_benchmark_rejects_invalid_concurrency(tmp_path, value):
    out = call_summary(tmp_path, concurrency=value)
    assert out.returncode == 1
    assert not out.stdout
    assert "round.json" in out.stderr
    assert "concurrency must be a positive integer" in out.stderr
    assert "Traceback" not in out.stderr


@pytest.mark.parametrize("value", [2, 2.0, "2"])
def test_benchmark_preserves_valid_concurrency(tmp_path, value):
    out = call_summary(tmp_path, concurrency=value)
    assert out.returncode == 0, out.stderr
    assert "| batch | normal | 2 | baseline |" in out.stdout


@pytest.mark.parametrize(("data", "diagnostic"), [
    ('{\n  "product":\n}'.encode(), "line 3, column 1"),
    (b'{"product":"\xff"}', "expected UTF-8"),
    (b'[]', "expected a JSON object"),
])
def test_benchmark_reports_unreadable_record_without_partial_table(tmp_path, data, diagnostic):
    assert call_summary(tmp_path).returncode == 0
    bad = tmp_path / "second.json"
    bad.write_bytes(data)
    out = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                         capture_output=True, text=True)
    assert out.returncode == 1
    assert not out.stdout
    assert "second.json" in out.stderr and diagnostic in out.stderr
    assert "Traceback" not in out.stderr


@pytest.mark.parametrize("field", ["scenario", "load", "product"])
def test_benchmark_reports_missing_group_field(tmp_path, field):
    assert call_summary(tmp_path).returncode == 0
    path = tmp_path / "incomplete.json"
    row = {"product": "candidate", "scenario": "batch", "load": "normal",
           "concurrency": 1, "samples_ms": [2]}
    del row[field]
    path.write_text(json.dumps(row), encoding="utf-8")
    out = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                         capture_output=True, text=True)
    assert out.returncode == 1
    assert not out.stdout
    assert f"incomplete.json: missing required field '{field}'" in out.stderr
    assert "Traceback" not in out.stderr


@pytest.mark.parametrize(("field", "value"), [
    ("scenario", []), ("scenario", 17), ("product", {}), ("product", "  "),
])
def test_benchmark_rejects_invalid_group_labels(tmp_path, field, value):
    out = call_summary(tmp_path, **{field: value})
    assert out.returncode == 1
    assert not out.stdout
    assert f"round.json: {field} must be a nonblank string" in out.stderr
    assert "Traceback" not in out.stderr


@pytest.mark.parametrize("load", [None, True, [], {}, "  ", float("nan"), float("inf")])
def test_invalid_load_cannot_match_a_named_baseline(tmp_path, load):
    # The old string conversion compared a missing load to the literal label "None".
    baseline = {"product": "base", "scenario": "batch", "load": str(load).strip() or "normal",
                "concurrency": 1, "samples_ms": [2]}
    (tmp_path / "base.json").write_text(json.dumps(baseline), encoding="utf-8")
    out = call_summary(tmp_path, load=load, product="peer", samples_ms=[20])
    assert out.returncode == 1
    assert not out.stdout
    assert "round.json: load must be a nonblank string or a finite number" in out.stderr
    assert "Traceback" not in out.stderr


@pytest.mark.parametrize("load", ["None", "1KB", 0, 1.5])
def test_valid_load_labels_and_numbers_remain_usable(tmp_path, load):
    out = call_summary(tmp_path, load=load)
    assert out.returncode == 0, out.stderr
    assert f"| batch | {load} | 1 | baseline |" in out.stdout


def test_multiline_labels_stay_in_one_benchmark_row(tmp_path):
    out = call_summary(tmp_path, scenario="batch\r\njob", load="normal\rload",
                       product="base\nline", version="build\none")
    assert out.returncode == 0, out.stderr
    rows = out.stdout.splitlines()
    assert len(rows) == 3, "line breaks in labels split the benchmark table"
    assert rows[0].endswith("| p50 vs base line |")
    assert rows[2].startswith("| batch job | normal load | 1 | base line | build one |")
    assert rows[2].endswith("| 1.00x |")


@pytest.mark.parametrize(("field", "extra"), [
    ("errors", '"errors": 4, "errors": 0'),
    ("samples_ms", '"samples_ms": [900], "samples_ms": [1]'),
    ("product", '"product": "other", "product": "candidate"'),
    ("scenario", '"scenario": "batch", "scen\\u0061rio": "web"'),
])
def test_duplicate_benchmark_fields_cannot_silently_change_evidence(tmp_path, field, extra):
    assert call_summary(tmp_path).returncode == 0
    path = tmp_path / "ambiguous.json"
    row = {"product": "candidate", "scenario": "batch", "load": "normal",
           "concurrency": 1, "samples_ms": [2], "errors": 0}
    row.pop(field)
    path.write_text(json.dumps(row)[:-1] + ", " + extra + "}", encoding="utf-8")
    out = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                         capture_output=True, text=True)
    assert out.returncode == 1
    assert not out.stdout
    assert out.stderr.strip() == f"{path}: duplicate JSON key {field!r}"


def test_benchmark_preserves_distinct_keys_in_separate_objects(tmp_path):
    out = call_summary(tmp_path, errors=1, metadata=[{"name": "a"}, {"name": "b"}])
    assert out.returncode == 0, out.stderr
    assert "| 33.3 |" in out.stdout


@pytest.mark.parametrize("kind", ["missing-link", "nested-json", "oversized-integer"])
def test_benchmark_reports_raw_loading_failure_without_partial_table(tmp_path, kind):
    assert call_summary(tmp_path).returncode == 0
    bad = tmp_path / "zz_bad.json"
    if kind == "missing-link":
        try:
            bad.symlink_to(tmp_path / "missing.json")
        except (OSError, NotImplementedError):
            pytest.skip("symlinks unavailable")
    elif kind == "nested-json":
        bad.write_text("[" * 2000 + "0" + "]" * 2000, encoding="utf-8")
    else:
        if not hasattr(sys, "set_int_max_str_digits"):
            pytest.skip("interpreter has no integer conversion limit")
        bad.write_text('{"load":' + "1" * 5000 + "}", encoding="utf-8")
    out = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                         capture_output=True, text=True)
    assert out.returncode == 1
    assert not out.stdout
    assert "zz_bad.json:" in out.stderr
    assert "Traceback" not in out.stderr
    if kind == "missing-link":
        assert "cannot read benchmark JSON" in out.stderr
    elif kind == "nested-json":
        # Newer JSON decoders may parse this depth and reject the array root.
        assert "invalid JSON" in out.stderr or "expected a JSON object" in out.stderr
    else:
        assert "invalid JSON" in out.stderr
