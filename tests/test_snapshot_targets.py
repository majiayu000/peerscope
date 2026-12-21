import json
import pathlib
import sys

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/adoption_stats.py"


@pytest.fixture
def collect(monkeypatch, capsys, tmp_path):
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    import adoption_stats as stats

    def run(name, day, value):
        stamp = f"2026-10-{day:02d}T00:00:00+00:00"
        monkeypatch.setattr(stats, "now_iso", lambda: stamp)
        monkeypatch.setitem(stats.KINDS, "hn", lambda n: [
            stats.row("hn", n, "stories_over_100pts", value, "all-time", "fixture")
        ])
        monkeypatch.setattr(sys, "argv", [str(SCRIPT), f"hn:{name}", "--snapshot", str(tmp_path)])
        assert stats.main() == 0
        return {row["metric"]: row["value"] for row in map(json.loads, capsys.readouterr().out.splitlines())}

    return run


def test_first_snapshot_is_not_a_comparison_with_another_query(collect):
    collect("org/project", 1, 70)
    assert collect("org__project", 2, 9) == {"stories_over_100pts": 9}


def test_resume_matching_history_across_an_intervening_query(collect):
    collect("org/project", 1, 70)
    collect("org__project", 2, 9)
    assert collect("org/project", 3, 76) == {
        "stories_over_100pts": 76, "stories_over_100pts_delta": 6, "stories_over_100pts_per_day": 3,
    }
    assert collect("org__project", 4, 5)["stories_over_100pts_delta"] == -4


def test_use_latest_matching_snapshot_even_when_name_contains_at(collect):
    collect("user@site", 1, 1)
    collect("user@site", 2, 8)
    collect("user_at_site", 2, 10)
    assert collect("user@site", 3, 9)["stories_over_100pts_delta"] == 1


def test_same_query_still_reports_a_measured_zero(collect):
    collect("topic", 1, 0)
    assert collect("topic", 2, 0)["stories_over_100pts_per_day"] == 0
