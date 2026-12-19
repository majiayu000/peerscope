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
    import json
    stats = json.loads(proc.stdout)
    assert stats["open"] == 1
    assert stats["first_response_sample_size"] == 0
    assert stats["median_hours_first_response_sampled"] is None
