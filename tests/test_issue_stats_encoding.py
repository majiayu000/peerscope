"""GitHub JSON and report titles survive independently restricted encodings."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/issue_stats.py"


@pytest.mark.parametrize("utf8,stdio", [("0", "utf-8"), ("1", "ascii"), ("0", "ascii")])
def test_unicode_title_survives_source_and_report_encodings(tmp_path, utf8, stdio):
    title = "修复 🌍"
    issue = {"number": 1, "title": title, "state": "OPEN",
             "createdAt": "2026-01-01T00:00:00Z", "updatedAt": "2026-01-02T00:00:00Z",
             "url": "https://example.invalid/1"}
    wire = json.dumps([issue], ensure_ascii=False).encode("utf-8")
    gh = tmp_path / "gh"
    gh.write_text(f"#!{sys.executable}\nimport sys\nsys.stdout.buffer.write({wire!r})\n",
                  encoding="ascii")
    gh.chmod(0o700)
    env = {**os.environ, "PATH": str(tmp_path), "LC_ALL": "C",
           "PYTHONCOERCECLOCALE": "0", "PYTHONUTF8": utf8, "PYTHONIOENCODING": stdio}
    proc = subprocess.run([sys.executable, SCRIPT, "example/repo", "--sample-comments", "0"],
                          env=env, capture_output=True)
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["top_reacted_open"][0]["title"] == title
