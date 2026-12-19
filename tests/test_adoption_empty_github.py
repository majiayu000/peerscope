"""GitHub adoption preserves observable metrics for repositories without history."""
import importlib.util
import json
import pathlib

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/adoption_stats.py"


def test_github_without_default_branch_keeps_available_metrics(monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("adoption_empty_repo", SCRIPT)
    stats = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stats)

    def run(branch, contributors):
        values = {
            "repos/sample/project": {"stargazers_count": 2, "forks_count": 0, "pushed_at": None},
            "graphql": {"data": {"repository": {
                "issues": {"totalCount": 1}, "pullRequests": {"totalCount": 0},
                "releases": {"totalCount": 0}, "defaultBranchRef": branch,
            }}},
            "repos/sample/project/contributors?per_page=100": contributors,
            "repos/sample/project/releases?per_page=10": [],
        }
        monkeypatch.setattr(stats, "gh", lambda path, *_: values[path])
        monkeypatch.setattr("sys.argv", [str(SCRIPT), "gh:sample/project"])
        code = stats.main()
        return code, {r["metric"]: r["value"] for r in map(json.loads, capsys.readouterr().out.splitlines())}

    empty = (0, {"stars": 2, "forks": 0, "pushed_at": None, "open_issues": 1,
                 "open_prs": 0, "commits": None, "bus_factor_50": None})
    assert run(None, None) == empty
    assert run({"target": {}}, None) == empty
    assert run({"target": {"history": {"totalCount": 0}}}, [{"contributions": 6}]) == (
        0, dict(empty[1], commits=0, bus_factor_50=1)
    )
