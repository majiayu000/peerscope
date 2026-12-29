import json
import shlex
import subprocess
import sys
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/issue_stats.py"


@pytest.mark.parametrize("flag,value", [("--days", "0"), ("--limit", "0"), ("--sample-comments", "-1")])
def test_invalid_counts_fail_before_source_lookup(tmp_path, monkeypatch, flag, value):
    gh = tmp_path / "gh"
    gh.write_text("#!/bin/sh\nprintf '[]'\n")
    gh.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path))
    proc = subprocess.run([sys.executable, SCRIPT, "example/repo", flag, value],
                          capture_output=True, text=True)
    assert proc.returncode == 2, proc.stdout
    assert f"argument {flag}:" in proc.stderr


def test_zero_comment_sample_retains_issue_counts(tmp_path, monkeypatch):
    gh = tmp_path / "gh"
    gh.write_text("""#!/bin/sh
printf '%s' '[{"number":1,"title":"A","state":"OPEN","createdAt":"2026-01-01T00:00:00Z","updatedAt":"2026-01-02T00:00:00Z","url":"https://example.invalid/a","comments":[{"createdAt":"2026-01-01T01:00:00Z"}]}]'
""")
    gh.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path))
    proc = subprocess.run([sys.executable, SCRIPT, "example/repo", "--sample-comments", "0"],
                          capture_output=True, text=True, check=True)
    stats = json.loads(proc.stdout)
    assert stats["open"] == 1
    assert stats["first_response_sample_size"] == 0
    assert stats["median_hours_first_response_sampled"] is None


def test_first_response_ignores_the_issue_opener(tmp_path, monkeypatch):
    def comment(login, hour):
        return {"author": {"login": login}, "createdAt": f"2026-01-01T{hour:02}:00:00Z"}

    issues = [
        {"number": number, "title": f"Issue {number}", "state": "OPEN",
         "createdAt": "2026-01-01T00:00:00Z", "updatedAt": "2026-01-02T00:00:00Z",
         "url": f"https://example.invalid/{number}", "author": {"login": "octo"},
         "comments": comments}
        for number, comments in [(1, [comment("OCTO", 1), comment("reader", 8)]),
                                 (2, [comment("octo", 3)])]
    ]
    gh = tmp_path / "gh"
    gh.write_text("#!/bin/sh\ncase \"$*\" in *title,author,state*) ;; *) exit 2;; esac\n"
                  f"printf '%s' {shlex.quote(json.dumps(issues))}\n")
    gh.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path))
    proc = subprocess.run([sys.executable, SCRIPT, "example/repo"],
                          capture_output=True, text=True, check=True)
    stats = json.loads(proc.stdout)
    assert stats["fetched"] == stats["open"] == 2
    assert stats["first_response_sample_size"] == 1
    assert stats["median_hours_first_response_sampled"] == 8.0


def test_first_response_ignores_undated_comments(tmp_path, monkeypatch):
    def comment(login, hour):
        return {"author": {"login": login}, "createdAt": f"2026-01-01T{hour:02}:00:00Z"}

    issues = [
        {"number": number, "title": f"Issue {number}", "state": "OPEN",
         "createdAt": "2026-01-01T00:00:00Z", "updatedAt": "2026-01-02T00:00:00Z",
         "url": f"https://example.invalid/{number}", "author": {"login": "octo"},
         "comments": comments}
        for number, comments in [(1, [comment("OCTO", 1), {"author": {"login": "missing-date"}},
                                      {"author": {"login": "null-date"}, "createdAt": None},
                                      comment("reader", 8)]),
                                 (2, [{"author": {"login": "undated"}, "createdAt": ""}])]
    ]
    gh = tmp_path / "gh"
    gh.write_text("#!/bin/sh\ncase \"$*\" in *title,author,state*) ;; *) exit 2;; esac\n"
                  f"printf '%s' {shlex.quote(json.dumps(issues))}\n")
    gh.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path))
    proc = subprocess.run([sys.executable, SCRIPT, "example/repo"],
                          capture_output=True, text=True, check=True)
    stats = json.loads(proc.stdout)
    assert stats["fetched"] == stats["open"] == 2
    assert stats["first_response_sample_size"] == 1
    assert stats["median_hours_first_response_sampled"] == 8.0


@pytest.mark.parametrize("limit,available,expected_rows,expected_truncated", [
    (3, 0, 0, False),
    (3, 2, 2, False),
    (3, 3, 3, True),
    (3, 4, 3, True),
    (1000, 1000, 1000, True),
    (1500, 999, 999, False),
    (1500, 1000, 1000, True),
    (1500, 1600, 1000, True),
])
def test_issue_search_cap_marks_possible_omissions(monkeypatch, capsys, limit,
                                                 available, expected_rows,
                                                 expected_truncated):
    import importlib.util

    spec = importlib.util.spec_from_file_location("issue_stats_cap", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    requested = []
    issue = {
        "number": 1, "title": "sample", "state": "OPEN",
        "createdAt": "2026-01-01T00:00:00Z", "updatedAt": "2026-01-02T00:00:00Z",
        "url": "https://example.invalid/1",
    }

    def fake_gh(args):
        requested.append(int(args[args.index("--limit") + 1]))
        return [dict(issue, number=n) for n in range(min(available, requested[-1], 1000))]

    monkeypatch.setattr(mod, "gh", fake_gh)
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "example/repo", "--limit",
                                     str(limit), "--sample-comments", "0"])
    assert mod.main() == 0
    stats = json.loads(capsys.readouterr().out)
    assert stats["fetched"] == expected_rows
    assert stats["open"] == expected_rows
    assert stats["truncated"] is expected_truncated
    assert requested == [min(limit, 1000)]
