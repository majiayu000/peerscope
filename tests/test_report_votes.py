"""Exercise the generated vote buttons and export with synthetic samples."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js to run the embedded viewer")
@pytest.mark.parametrize("sample, variant", [("s1", "A | B"), ("s|2", "原版"), ("plain", "base")])
def test_blind_vote_identity_and_replacement(tmp_path, sample, variant):
    manifest = {"samples": [{"id": sample, "input": {}, "variants": [{"name": variant}]}]}
    (tmp_path / "report.json").write_text(json.dumps(manifest))
    subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], check=True)
    page = (tmp_path / "report.html").read_text(encoding="utf-8")
    data, script = re.findall(r"<script[^>]*>(.*?)</script>", page, flags=re.S)
    # Parse the button attributes from the generated grid, then capture the download body.
    pre = r"""
const location = {hash:'#mode=grid&blind=1'};
const window = {addEventListener(){}};
let buttons, output;
const Blob = class {constructor(parts) {output = parts.join('')}};
const URL = {createObjectURL(){}};
const download = {};
const view = {querySelectorAll(q) {
    if (q !== '[data-v]') return [];
    return buttons = [...view.innerHTML.matchAll(/<button [^>]*data-v="[^"]*"[^>]*>/g)].map(([tag]) => ({
        dataset: Object.fromEntries([...tag.matchAll(/data-(\w+)="([^"]*)"/g)].map(([,k,v]) => [k,v]))
    }));
}};
const root = {querySelector: q => ({'.view':view, '[data-export]':download}[q] || {classList:{toggle(){}}}),
              querySelectorAll: () => []};
const document = {
    getElementById: id => ({cmp:root, data:{textContent:raw}}[id] || {style:{}}),
    querySelector: () => ({dataset:{t:'cmp'}}), querySelectorAll: () => [],
    addEventListener(){}, createElement: () => ({click(){}})
};
"""
    post = """
const assert = require('node:assert/strict');
buttons[0].onclick();
assert.match(view.innerHTML, /class="ctl on"[^>]*>好</);
buttons[2].onclick();
assert.doesNotMatch(view.innerHTML, /class="ctl on"[^>]*>好</);
assert.match(view.innerHTML, /class="ctl on"[^>]*>差</);
download.onclick();
process.stdout.write(output);
"""
    result = subprocess.run(["node", "-"], input=f"const raw={json.dumps(data)};\n" + pre + script + post,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["votes"] == [
        {"sample": sample, "blind_label": "方案 A", "variant": variant, "vote": "差"}
    ]
