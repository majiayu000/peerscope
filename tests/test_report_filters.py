"""Exercise tag changes in the generated viewer without a browser or media decoder."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js to run the embedded viewer")
def test_empty_filter_clears_media_and_recovers(tmp_path):
    samples = [{"id": tag, "title": tag, "tags": [tag], "input": {"src": "clip.mp4"}}
               for tag in ("day", "night")]
    (tmp_path / "clip.mp4").touch()
    (tmp_path / "report.json").write_text(json.dumps({"samples": samples}))
    subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], check=True)
    page = (tmp_path / "report.html").read_text(encoding="utf-8")
    data, script = re.findall(r"<script[^>]*>(.*?)</script>", page, flags=re.S)
    # Minimal DOM: keep the hash listener and derive video presence from rendered markup.
    pre = r"""
const assert = require('node:assert/strict');
const location = {hash:'#mode=grid&s=night'};
let change;
const window = {addEventListener: (_, fn) => change = fn};
const controls = {style:{}, querySelector: () => ({})};
const clip = {currentTime:0, paused:false, pause(){ this.paused=true }};
const view = {querySelectorAll: q => q === 'video' && view.innerHTML.includes('<video ') ? [clip] : []};
const widgets = {'.tags':{}, '.list':{}, '.view':view, '[data-blind]':{classList:{toggle(){}}}};
const root = {querySelector: q => widgets[q] || {}, querySelectorAll: () => []};
const document = {
    getElementById: id => ({cmp:root, vctl:controls, data:{textContent:raw}}[id] || {}),
    querySelector: () => ({dataset:{t:'cmp'}}), querySelectorAll: () => [], addEventListener(){}
};
"""
    post = r"""
assert.match(view.innerHTML, /<b>night<\/b>/);
assert.equal(controls.style.display, 'flex');
location.hash = '#mode=grid&tags=day,night';
change();
assert.match(widgets['.tags'].innerHTML, /0\/2/);
assert.equal(widgets['.list'].innerHTML, '');
assert.match(view.innerHTML, /没有符合筛选的样本/);
assert.doesNotMatch(view.innerHTML, /<video|<b>night<\/b>/);
assert.equal(controls.style.display, 'none');
assert.equal(clip.paused, true);
location.hash = '#mode=grid&tags=';
change();
assert.match(view.innerHTML, /<b>night<\/b>/);
location.hash = '#mode=grid&tags=day';
change();
assert.match(view.innerHTML, /<b>day<\/b>/);
assert.equal(controls.style.display, 'flex');
"""
    subprocess.run(["node", "-"], input=f"const raw={json.dumps(data)};\n" + pre + script + post,
                   text=True, check=True)
