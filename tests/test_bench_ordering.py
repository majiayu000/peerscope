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


def test_reuses_decoded_round_samples_and_preserves_empty_rounds(tmp_path, monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("bench_summary", SCRIPT)
    bench = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bench)
    for r, values in enumerate(([], [5, 1, 3], [], [8, 4], [6, 2])):
        row = {"product": "base", "scenario": "batch", "load": "normal",
               "concurrency": 1, "round": r, "samples_ms": values, "errors": 1}
        (tmp_path / f"{r}.json").write_text(json.dumps(row))
    decoded = []
    measured = []
    original_loads = bench.json.loads
    original_pct = bench._pct_sorted

    def capture_load(*args, **kwargs):
        result = original_loads(*args, **kwargs)
        decoded.append(result["samples_ms"])
        return result

    def capture_pct(values, q):
        measured.append((values, q, tuple(values)))
        return original_pct(values, q)

    monkeypatch.setattr(bench.json, "loads", capture_load)
    monkeypatch.setattr(bench, "_pct_sorted", capture_pct)
    monkeypatch.setattr("sys.argv", [str(SCRIPT), str(tmp_path)])
    assert bench.main() == 0
    text = capsys.readouterr().out
    assert "| 7 | 4.00 | 7.40 | 7.88 |" in text
    assert "| 41.7 |" in text
    # Each round median receives its decoded list (no scratch sorted copy).
    for sample, (used, quantile, ordered) in zip(
        (values for values in decoded if values), measured[:3]
    ):
        assert quantile == 0.5
        assert used is sample
        assert ordered == tuple(sorted(ordered))
    # The same first nonempty list becomes the pooled list. Empty parsed
    # rounds never replace its identity or contribute a p50 observation.
    assert measured[3][0] is decoded[1]
    assert all(row[0] is decoded[1] for row in measured[3:])
    assert measured[3][2] == (1, 2, 3, 4, 5, 6, 8)
