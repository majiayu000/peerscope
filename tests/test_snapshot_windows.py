import json
import pathlib
import sys

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/adoption_stats.py"


@pytest.mark.parametrize("metric", ["downloads_delta", "downloads_per_day"])
def test_derived_rows_distinguish_source_windows(monkeypatch, capsys, tmp_path, metric):
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    import adoption_stats as stats
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "crate:demo", "--snapshot", str(tmp_path)])
    first = "2026-10-01T00:00:00+00:00"
    for stamp, total, recent in [(first, 100, 60), ("2026-10-03T00:00:00+00:00", 110, 56)]:
        monkeypatch.setattr(stats, "now_iso", lambda: stamp)
        monkeypatch.setattr(stats, "fetch", lambda url: {
            "crate": {"downloads": total, "recent_downloads": recent}
        })
        assert stats.main() == 0
        rows = list(map(json.loads, capsys.readouterr().out.splitlines()))

    derived = [r for r in rows if r["metric"] == metric]
    assert len(derived) == 2
    assert {r["window"] for r in derived} == {f"since {first}"}
    assert {r.get("source_window"): r["value"] for r in derived} == (
        {"all-time": 10, "90d": -4} if metric == "downloads_delta" else {"all-time": 5, "90d": -2}
    )
    saved = list(map(json.loads, (tmp_path / "crate_demo.jsonl").read_text().splitlines()))
    assert [r["window"] for r in saved] == ["all-time", "90d"] * 2
    assert all("source_window" not in r for r in saved)


def test_snapshot_deltas_do_not_treat_booleans_as_measurements(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    import adoption_stats as stats

    def snapshot(stamp, values):
        return [
            {"metric": key, "window": "now", "fetched_at": stamp, "value": value}
            for key, value in values.items()
        ]

    prev = snapshot("2026-10-01T00:00:00+00:00", {"old_flag": True, "new_flag": 0, "real": 3})
    cur = snapshot("2026-10-03T00:00:00+00:00", {"old_flag": 5, "new_flag": False, "real": 0})
    assert [(r["metric"], r["value"]) for r in stats.snapshot_deltas(prev, cur)] == [
        ("real_delta", -3), ("real_per_day", -1.5),
    ]


def test_snapshot_history_accepts_blank_separator_lines(monkeypatch, capsys, tmp_path):
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    import adoption_stats as stats

    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "crate:demo", "--snapshot", str(tmp_path)])
    monkeypatch.setattr(stats, "now_iso", lambda: "2026-10-01T00:00:00+00:00")
    monkeypatch.setattr(stats, "fetch", lambda url: {"crate": {"downloads": 100}})
    assert stats.main() == 0
    capsys.readouterr()
    history = tmp_path / "crate_demo.jsonl"
    with history.open("a") as stream:
        stream.write("\n   \t\n")
    monkeypatch.setattr(stats, "now_iso", lambda: "2026-10-03T00:00:00+00:00")
    monkeypatch.setattr(stats, "fetch", lambda url: {"crate": {"downloads": 110}})
    assert stats.main() == 0
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    delta = next(row for row in rows if row["metric"] == "downloads_delta")
    assert delta["value"] == 10
    assert delta["source_window"] == "all-time"


def test_snapshot_deltas_ignore_nonfinite_source_measurements(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    import adoption_stats as stats

    def snapshot(stamp, values):
        return [
            {"metric": key, "window": "now", "fetched_at": stamp, "value": value}
            for key, value in values.items()
        ]

    prev = snapshot("2026-10-01T00:00:00+00:00", {
        "old_nan": float("nan"), "new_inf": 1, "old_inf": float("inf"),
        "new_nan": 2, "valid": 10,
    })
    cur = snapshot("2026-10-03T00:00:00+00:00", {
        "old_nan": 1, "new_inf": float("-inf"), "old_inf": 3,
        "new_nan": float("nan"), "valid": 7,
    })
    assert [(r["metric"], r["value"]) for r in stats.snapshot_deltas(prev, cur)] == [
        ("valid_delta", -3), ("valid_per_day", -1.5),
    ], "nonfinite measurements became snapshot deltas"
