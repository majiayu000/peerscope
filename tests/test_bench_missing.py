import json
import pathlib
import subprocess
import sys
from unittest import SkipTest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/bench_summary.py"


def summarize(tmp_path, base_samples, peer_samples, errors=0):
    for product, samples in (("base", base_samples), ("peer", peer_samples)):
        row = {"product": product, "version": "1", "scenario": "batch", "load": "1KB",
               "concurrency": 1, "round": 1, "samples_ms": samples,
               "errors": errors if product == "peer" else 0}
        (tmp_path / f"{product}.json").write_text(json.dumps(row))
    out = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path), "--baseline", "base"],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return [[cell.strip() for cell in line.strip("|").split("|")]
            for line in out.stdout.splitlines()[2:]]


def test_no_attempts_is_not_a_measured_zero(tmp_path):
    base, peer = summarize(tmp_path, [10], [])
    assert peer[5:] == ["0", "-", "-", "-", "-", "-", "-", "-"]
    assert base[10] == "0.0" and base[12] == "1.00x"


def test_failed_attempts_still_have_an_error_rate(tmp_path):
    _, peer = summarize(tmp_path, [10], [], errors=3)
    assert peer[6:10] == ["-"] * 4
    assert peer[10:] == ["100.0", "-", "-"]


def test_zero_baseline_preserves_measured_latency_not_a_ratio(tmp_path):
    base, peer = summarize(tmp_path, [0, 0, 1], [2])
    assert base[6] == "0.00" and peer[6] == "2.00"
    assert base[12] == peer[12] == "-"


def test_measured_zero_and_nonzero_errors_remain_numeric(tmp_path):
    _, peer = summarize(tmp_path, [10], [0, 0, 2], errors=1)
    assert peer[6] == "0.00" and peer[10] == "25.0" and peer[12] == "0.00x"


def test_unknown_baseline_fails_without_a_misleading_table(tmp_path):
    row = {"product": "base", "scenario": "batch", "load": "1KB",
           "concurrency": 1, "samples_ms": [10]}
    (tmp_path / "base.json").write_text(json.dumps(row))
    command = [sys.executable, str(SCRIPT), str(tmp_path)]
    inferred = subprocess.run(command, capture_output=True, text=True, check=True)
    named = subprocess.run(command + ["--baseline", "base"], capture_output=True,
                           text=True, check=True)
    assert inferred.stdout == named.stdout
    unknown = subprocess.run(command + ["--baseline", "bsae"], capture_output=True,
                             text=True)
    assert unknown.returncode == 1
    assert not unknown.stdout
    assert "unknown baseline 'bsae'" in unknown.stderr


def test_benchmark_walks_json_named_directories_without_reading_them(tmp_path):
    row = {"product": "base", "scenario": "batch", "load": "1KB",
           "concurrency": 1, "samples_ms": [10]}
    source = tmp_path / "sample.json"
    source.write_text(json.dumps(row), encoding="utf-8")
    command = [sys.executable, str(SCRIPT), str(tmp_path)]
    baseline = subprocess.run(command, capture_output=True, text=True, check=True)
    folder = tmp_path / "batch.json"
    folder.mkdir()
    source.rename(folder / source.name)
    nested = subprocess.run(command, capture_output=True, text=True)
    assert nested.returncode == 0, nested.stderr
    assert nested.stdout == baseline.stdout


def test_benchmark_distinguishes_non_directory_inputs_from_empty_directory(tmp_path):
    source = tmp_path / "sample.json"
    source.write_text("{}", encoding="utf-8")
    command = [sys.executable, str(SCRIPT)]
    empty = tmp_path / "empty"
    empty.mkdir()
    for invalid in (source, tmp_path / "missing"):
        result = subprocess.run(command + [str(invalid)], capture_output=True, text=True)
        assert result.returncode == 1
        assert not result.stdout
        assert result.stderr.strip() == f"{invalid}: expected a benchmark raw directory"
    result = subprocess.run(command + [str(empty)], capture_output=True, text=True)
    assert result.returncode == 1
    assert not result.stdout
    assert result.stderr.strip() == "no raw files found"


def test_benchmark_labels_keep_pipes_inside_markdown_cells(tmp_path):
    row = {"product": "base | lite", "scenario": "batch | interactive",
           "load": "small | medium", "version": r"preview\|beta",
           "concurrency": 1, "samples_ms": [10]}
    (tmp_path / "base.json").write_text(json.dumps(row), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(tmp_path), "--baseline", row["product"]],
        capture_output=True, text=True, check=True,
    )
    header, _, data = result.stdout.splitlines()
    assert header.endswith(r"| p50 vs base \| lite |")
    assert data.startswith(r"| batch \| interactive | small \| medium | 1 | base \| lite | preview\\\|beta |")
    assert data.endswith("| 1.00x |")


def test_unreadable_subtree_cannot_publish_a_partial_benchmark(tmp_path):
    row = {"product": "base", "scenario": "batch", "load": "1KB",
           "concurrency": 1, "samples_ms": [10]}
    (tmp_path / "base.json").write_text(json.dumps(row), encoding="utf-8")
    nested = tmp_path / "second-run"
    nested.mkdir()
    (nested / "peer.json").write_text(json.dumps(row | {"product": "peer"}), encoding="utf-8")
    command = [sys.executable, str(SCRIPT), str(tmp_path)]
    complete = subprocess.run(command, capture_output=True, text=True, check=True)
    assert "| base |" in complete.stdout and "| peer |" in complete.stdout

    mode = nested.stat().st_mode
    try:
        nested.chmod(0)
        try:
            list(nested.iterdir())
        except PermissionError:
            pass
        else:
            raise SkipTest("directory remains readable with these filesystem permissions")
        result = subprocess.run(command, capture_output=True, text=True)
    finally:
        nested.chmod(mode)
    assert result.returncode == 1
    assert not result.stdout
    assert f"{nested}: cannot scan benchmark directory:" in result.stderr
    assert "Traceback" not in result.stderr
