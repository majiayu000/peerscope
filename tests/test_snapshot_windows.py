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
