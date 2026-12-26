"""Resuming must never truncate a saved state that cannot round-trip to UTF-8."""
import json
import pathlib
import subprocess
import sys

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/init_workspace.py"


def resume(root, custom):
    state = root / "state.json"
    original = json.dumps({"name": "demo", "premise": {}, "peers": [], "rounds": [],
                           "custom": custom}, ensure_ascii=True).encode("ascii")
    state.write_bytes(original)
    result = subprocess.run([sys.executable, str(SCRIPT), str(root), "--stage", "2",
                             "--name", "demo", "--date", "20261225"],
                            capture_output=True, encoding="utf-8")
    return result, state, original


@pytest.mark.parametrize("custom", [{"note": "\ud800"}, {"\udc00": "note"}], ids=["value", "key"])
def test_lone_surrogate_preserves_original_and_does_not_seed_round(tmp_path, custom):
    result, state, original = resume(tmp_path, custom)
    assert state.read_bytes() == original
    assert list(tmp_path.iterdir()) == [state]
    assert result.returncode == 1 and not result.stdout
    assert "state.json" in result.stderr and "Unicode" in result.stderr
    assert "Traceback" not in result.stderr


def test_valid_escaped_surrogate_pair_round_trips(tmp_path):
    result, state, _ = resume(tmp_path, {"note": "🚀"})
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["resumed"] is True
    assert json.loads(state.read_text(encoding="utf-8"))["custom"] == {"note": "🚀"}
