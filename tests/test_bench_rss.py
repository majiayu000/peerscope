"""Peak RSS needs one value per group, not one per raw record."""
import collections
import importlib.util
import json
import pathlib

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/bench_summary.py"


def test_rss_peak_retains_only_one_value_per_group(tmp_path, monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("bench_summary", SCRIPT)
    bench = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bench)
    expected = {
        "peak": ([3, "9.75", 5, None, 6] * 41, "10"),
        "missing": ([None] * 4, "-"),
        "zero": ([0, "-0.0", 0] * 3, "0"),
        "negative-zero": (["-0.0", 0, None] * 3, "-0"),
    }
    for product, (values, _) in expected.items():
        for index, value in enumerate(values):
            row = {"product": product, "scenario": "batch", "load": "normal",
                   "concurrency": 1, "round": index, "samples_ms": [],
                   "errors": 1}
            if index % 2 == 0 or value is not None:
                row["rss_mb"] = value
            (tmp_path / f"{product}-{index:04d}.json").write_text(json.dumps(row))
    groups = []

    def capture(factory):
        group = collections.defaultdict(factory)
        groups.append(group)
        return group

    monkeypatch.setattr(bench, "defaultdict", capture)
    monkeypatch.setattr("sys.argv", [str(SCRIPT), str(tmp_path), "--baseline", "peak"])
    assert bench.main() == 0
    output = capsys.readouterr()
    assert not output.err
    rows = {line.split("|")[4].strip(): line.split("|")[12].strip()
            for line in output.out.splitlines()[2:]}
    assert rows == {product: cell for product, (_, cell) in expected.items()}
    assert len(groups) == 1
    assert len(groups[0]) == len(expected)
    assert all(group["rss"] is None or isinstance(group["rss"], float)
               for group in groups[0].values())
