"""Measure sorts via the same benchmark CLI entry point used by the report."""
import importlib.util
import json
import pathlib

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/bench_summary.py"


def test_sorts_pooled_samples_without_copying_group_lists(tmp_path, monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("bench_summary", SCRIPT)
    bench = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bench)
    for product, increments in (("base", [0, 0]), ("peer", [1, 5])):
        for r, offset in enumerate(increments):
            row = {"product": product, "scenario": "batch", "load": "normal",
                   "concurrency": 1, "round": r, "samples_ms": [5 + offset, 1 + offset]}
            (tmp_path / f"{product}-{r}.json").write_text(json.dumps(row))
    pooled_sorts = []

    def observe(values, *args, **kwargs):
        if isinstance(values, list) and len(values) == 4 and all(type(v) == int for v in values):
            pooled_sorts.append(tuple(values))
        return sorted(values, *args, **kwargs)

    monkeypatch.setattr(bench, "sorted", observe, raising=False)
    monkeypatch.setattr("sys.argv", [str(SCRIPT), str(tmp_path), "--baseline", "base"])
    assert bench.main() == 0
    lines = capsys.readouterr().out.splitlines()
    assert "| 4 | 3.00 | 5.00 | 5.00 |" in lines[2]
    assert "| 4 | 6.00 | 9.40 | 9.88 |" in lines[3]
    assert lines[3].endswith("| 2.00x |")
    assert pooled_sorts == []
