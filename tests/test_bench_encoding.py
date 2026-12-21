"""Benchmark JSON uses the same UTF-8 format in every process locale."""
import json
import os
from pathlib import Path
import subprocess
import sys

SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/bench_summary.py"


def test_non_ascii_benchmark_json_matches_escaped_input_under_ascii_locale(tmp_path):
    fixture = {"product": "样本", "scenario": "读取", "concurrency": 1,
               "load": "常规", "samples_ms": [2, 4], "version": "预览"}
    env = dict(os.environ, LC_ALL="C", PYTHONCOERCECLOCALE="0",
               PYTHONUTF8="0", PYTHONIOENCODING="utf-8")
    raw = tmp_path / "sample.json"

    def summarize(ensure_ascii):
        raw.write_text(json.dumps(fixture, ensure_ascii=ensure_ascii), encoding="utf-8")
        return subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)],
                              env=env, capture_output=True, check=False)

    escaped = summarize(True)
    assert escaped.returncode == 0, escaped.stderr
    assert "| 读取 | 常规 | 1 | 样本 | 预览 |".encode() in escaped.stdout
    literal = summarize(False)
    assert literal.returncode == 0, literal.stderr
    assert literal.stdout == escaped.stdout
