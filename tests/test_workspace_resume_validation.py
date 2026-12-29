import json
import pathlib
import subprocess
import sys

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/init_workspace.py"


def invoke(root):
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(root), "--stage", "2", "--name", "demo",
         "--date", "20261225"],
        capture_output=True, text=True,
    )


VALID = {"name": "demo", "premise": {"confirmed": True, "confirmed_by": "user"},
         "peers": [], "rounds": ["20261224-s1"]}


@pytest.mark.parametrize(("contents", "message"), [
    (b'{"rounds":', "invalid JSON"),
    (b'{"rounds":["old"],"premise":{},"peers":[],"rounds":[]}', "duplicate JSON key 'rounds'"),
    (b'{"rounds":[],"peers":[],"premise":{"confirmed":false,"confirmed":true,"confirmed_by":"user"}}',
     "duplicate JSON key 'confirmed'"),
    (b'{"name":"\xff"}', "expected UTF-8"),
    (b"[]", "expected a JSON object"),
    (json.dumps(VALID | {"premise": None}).encode(), "premise"),
    (json.dumps(VALID | {"peers": {}}).encode(), "peers"),
    (json.dumps(VALID | {"rounds": "20261224-s1"}).encode(), "rounds"),
    (json.dumps(VALID | {"tiers": []}).encode(), "tiers"),
    (json.dumps(VALID | {"tiers": {"20261225-s2": "unknown"}}).encode(), "tier"),
    (json.dumps({"name": "incomplete"}).encode(), "premise"),
    *((b'{"rounds":[],"premise":{},"peers":[],"metadata":{"samples":[' + token + b']}}',
       "non-finite or out-of-range number")
      for token in (b"NaN", b"Infinity", b"-Infinity", b"1e400", b"-1e400")),
])
def test_invalid_saved_state_fails_before_writing_round(tmp_path, contents, message):
    state = tmp_path / "state.json"
    state.write_bytes(contents)
    result = invoke(tmp_path)
    assert result.returncode == 1, result.stdout + result.stderr
    assert not result.stdout
    assert "state.json" in result.stderr and message in result.stderr
    assert "Traceback" not in result.stderr
    assert state.read_bytes() == contents
    assert sorted(p.name for p in tmp_path.iterdir()) == ["state.json"]


def test_resume_old_state_without_tiers_preserves_other_data(tmp_path):
    state = tmp_path / "state.json"
    original = VALID | {"custom": {"preserve": True, "name": "separate scope", "samples": [1.5, 1e300, "NaN"]}}
    state.write_text(json.dumps(original), encoding="utf-8")
    result = invoke(tmp_path)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["resumed"] is True
    saved = json.loads(state.read_text(encoding="utf-8"))
    assert saved == original | {
        "rounds": ["20261224-s1", "20261225-s2"],
        "stage": 2, "tiers": {"20261225-s2": "standard"},
    }
