"""Exercise generated comparison-player controls with synthetic video clocks."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js to run the embedded viewer")
def test_frame_controls_keep_all_videos_on_one_timestamp(tmp_path):
    samples = [{"id": "clip", "fps": 25, "input": {"src": "input.mp4"},
                "variants": [{"name": "A", "src": "a.mp4"}, {"name": "B", "src": "b.mp4"}]}]
    for name in ("input.mp4", "a.mp4", "b.mp4"):
        (tmp_path / name).touch()
    (tmp_path / "report.json").write_text(json.dumps({"samples": samples}), encoding="utf-8")
    subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], check=True)
    data, script = re.findall(r"<script[^>]*>(.*?)</script>",
                              (tmp_path / "report.html").read_text(encoding="utf-8"), flags=re.S)
    pre = r"""
const assert = require('node:assert/strict');
const location = {hash:'#mode=grid'};
const window = {addEventListener(){}};
const buttons = {};
const controls = {style:{}, querySelector: q => buttons[q] ??= {}};
const clips = [1, 1, 1].map(currentTime => ({currentTime, paused:false, pause(){this.paused=true}}));
const view = {querySelectorAll: q => q === 'video' ? clips : [], contains: clip => clips.includes(clip)};
const widgets = {'.tags':{}, '.list':{}, '.view':view, '[data-blind]':{classList:{toggle(){}}}};
const root = {querySelector: q => widgets[q] || {}, querySelectorAll: () => []};
const document = {
    getElementById: id => ({cmp:root, vctl:controls, data:{textContent:raw}}[id] || {}),
    querySelector: () => ({dataset:{t:'cmp'}}), querySelectorAll: () => [], addEventListener(){}
};
"""
    post = r"""
assert.match(media({src:'https://example.test/clip.MP4?rev=2#t=1'}), /^<video /);
assert.match(media({src:'https://example.test/chart.png?name=clip.mp4'}), /^<img /);
const times = () => clips.map(v => v.currentTime);
buttons['[data-c=next]'].onclick();
assert.deepEqual(times(), [1.04, 1.04, 1.04], 'step forward once');
clips.forEach(v => {v.paused=false});
buttons['[data-c=prev]'].onclick();
assert.deepEqual(times(), [1, 1, 1], 'step backward once from the same master time');
assert.ok(clips.every(v => v.paused));
clips.forEach((v, i) => {v.currentTime=.02+i});
buttons['[data-c=prev]'].onclick();
assert.deepEqual(times(), [0, 0, 0], 'clamp all clips at zero');
const old=clips[0];
old.currentTime=4;
old.ontimeupdate();
assert.equal(buttons['.t'].textContent,'4.00s');
clips.splice(0,clips.length,{currentTime:0});
syncVideos(view,{});
assert.equal(buttons['.t'].textContent,'0.00s');
old.currentTime=5;
old.ontimeupdate();
assert.equal(buttons['.t'].textContent,'0.00s');
clips[0].currentTime=1;
clips[0].ontimeupdate();
assert.equal(buttons['.t'].textContent,'1.00s');
"""
    result = subprocess.run(["node", "-"], input=f"const raw={json.dumps(data)};\n" + pre + script + post,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
