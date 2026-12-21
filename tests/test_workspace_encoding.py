"""Workspace files use UTF-8 regardless of the invoking Python locale."""
import json
import os
from pathlib import Path
import subprocess
import sys


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/init_workspace.py"


def test_init_and_resume_unicode_workspace_under_ascii_locale(tmp_path):
    root = tmp_path / "workspace"
    product = "示例 Café"
    env = {**os.environ, "LC_ALL": "C", "PYTHONUTF8": "0",
           "PYTHONCOERCECLOCALE": "0", "PYTHONIOENCODING": "utf-8"}
    command = [sys.executable, str(SCRIPT), str(root), "--stage", "1",
               "--name", product, "--date", "20261219"]
    first = subprocess.run(command, env=env, capture_output=True, encoding="utf-8")
    assert first.returncode == 0, first.stderr
    assert json.loads(first.stdout)["resumed"] is False
    state = root / "state.json"
    readme = root / "rounds" / "20261219-s1" / "00-README.md"
    assert json.loads(state.read_text(encoding="utf-8"))["name"] == product
    assert product in readme.read_text(encoding="utf-8")
    baseline = state.read_bytes(), readme.read_bytes()
    second = subprocess.run(command, env=env, capture_output=True, encoding="utf-8")
    assert second.returncode == 0, second.stderr
    assert json.loads(second.stdout)["resumed"] is True
    assert (state.read_bytes(), readme.read_bytes()) == baseline


def test_init_with_surrogateescaped_utf8_name(tmp_path):
    # Model the argv that CPython on Unix constructs under an ASCII locale.
    script = """
import runpy, sys
path, product_hex, root = sys.argv[1:]
product = bytes.fromhex(product_hex).decode("ascii", "surrogateescape")
sys.argv = [path, root, "--stage", "1", "--name", product, "--date", "20261219"]
runpy.run_path(path, run_name="__main__")
"""
    product = "示例 Café"
    command = [sys.executable, "-c", script, str(SCRIPT), product.encode().hex(),
               str(tmp_path / "valid")]
    result = subprocess.run(command, capture_output=True, encoding="utf-8")
    assert result.returncode == 0, result.stderr
    state = tmp_path / "valid" / "state.json"
    assert json.loads(state.read_text(encoding="utf-8"))["name"] == product

    command[-2:] = ["ff", str(tmp_path / "invalid")]
    bad = subprocess.run(command, capture_output=True, encoding="utf-8")
    assert bad.returncode == 2
    assert "--name must be valid UTF-8" in bad.stderr
    assert not (tmp_path / "invalid").exists()


def test_new_round_headers_keep_the_existing_workspace_name(tmp_path):
    root = tmp_path / "workspace"

    def start(name, date):
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(root), "--stage", "1",
             "--name", name, "--date", date],
            capture_output=True, encoding="utf-8",
        )

    first = start("Product Café", "20261219")
    assert first.returncode == 0, first.stderr
    old = Path(json.loads(first.stdout)["round"]) / "00-README.md"
    original = old.read_bytes()
    second = start("Different display name", "20261220")
    assert second.returncode == 0, second.stderr
    resumed = json.loads(second.stdout)
    assert resumed["resumed"] is True
    state = json.loads((root / "state.json").read_text(encoding="utf-8"))
    assert state["name"] == "Product Café"
    for name in ("00-README.md", "02-my-plan.md"):
        heading = (Path(resumed["round"]) / name).read_text(encoding="utf-8")
        assert heading.startswith("# Product Café — ")
    assert old.read_bytes() == original
