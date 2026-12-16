import json
import pathlib
import subprocess
import sys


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
