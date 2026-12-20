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


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js to run the embedded viewer")
def test_tag_hash_roundtrips_commas(tmp_path):
    samples = [
        {"id": "literal", "title": "literal", "tags": ["night,rain", "夜景 & +%="],
         "input": {"src": "clip.png"}},
        {"id": "separate", "title": "separate", "tags": ["night", "rain", "夜景 & +%="],
         "input": {"src": "clip.png"}},
    ]
    (tmp_path / "clip.png").touch()
    (tmp_path / "report.json").write_text(json.dumps({"samples": samples}))
    subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], check=True)
    page = (tmp_path / "report.html").read_text(encoding="utf-8")
    data, script = re.findall(r"<script[^>]*>(.*?)</script>", page, flags=re.S)
    pre = r"""
const assert = require('node:assert/strict');
function openReport(hash='#mode=grid&zoom=2') {
const location = {hash};
const history = {replaceState: (_, __, fragment) => { location.hash = fragment }};
const window = {addEventListener(){}};
const controls = {style:{}, querySelector: () => ({})};
const view = {querySelectorAll: () => []};
const widgets = {'.tags':{}, '.list':{}, '.view':view, '[data-blind]':{classList:{toggle(){}}}};
const chips = [...new Set(JSON.parse(raw).samples.flatMap(s=>s.tags))].map(tag=>({dataset:{tag}}));
const root = {querySelector: q => widgets[q] || {}, querySelectorAll: q=>q==='[data-tag]'?chips:[]};
const document = {
    getElementById: id => ({cmp:root, vctl:controls, data:{textContent:raw}}[id] || {}),
    querySelector: () => ({dataset:{t:'cmp'}}), querySelectorAll: () => [], addEventListener(){}
};
"""
    post = r"""
return {
    click(tag){chips.find(b=>b.dataset.tag===tag).onclick()},
    get hash(){return location.hash},
    get tags(){return st.tags},
    get ids(){return Array.from(widgets['.list'].innerHTML.matchAll(/data-s="([^"]+)"/g),m=>m[1])},
    get zoom(){return st.zoom}
};
}
const literal = openReport();
literal.click('night,rain');
literal.click('夜景 & +%=');
assert.deepEqual(literal.ids, ['literal']);
const reloaded = openReport(literal.hash);
assert.deepEqual(reloaded.tags, ['night,rain', '夜景 & +%=']);
assert.deepEqual(reloaded.ids, ['literal']);
assert.equal(reloaded.zoom, 2);
const separate = openReport();
separate.click('night');
separate.click('rain');
assert.deepEqual(openReport(separate.hash).ids, ['separate']);
separate.click('night');
separate.click('rain');
assert.deepEqual(openReport(separate.hash).tags, []);
const legacy = openReport('#mode=grid&tags=night%2Crain&zoom=2');
assert.deepEqual(legacy.tags, ['night', 'rain']);
assert.deepEqual(legacy.ids, ['separate']);
"""
    subprocess.run(["node", "-"], input=f"const raw={json.dumps(data)};\n" + pre + script + post,
                   text=True, check=True)


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js to run the embedded viewer")
def test_first_theme_toggle_switches_away_from_system_theme(tmp_path):
    (tmp_path / "clip.png").touch()
    (tmp_path / "report.json").write_text(json.dumps({
        "samples": [{"id": "sample", "title": "sample", "input": {"src": "clip.png"}}],
    }))
    subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], check=True)
    page = (tmp_path / "report.html").read_text(encoding="utf-8")
    data, script = re.findall(r"<script[^>]*>(.*?)</script>", page, flags=re.S)
    pre = r"""
const assert = require('node:assert/strict');
function openReport(systemDark) {
const location = {hash:'#mode=grid'};
const window = {addEventListener(){}, matchMedia(query){
    assert.equal(query, '(prefers-color-scheme: dark)');
    return {matches:systemDark};
}};
const controls = {style:{}, querySelector:()=>({})};
const view = {querySelector:()=>null, querySelectorAll:()=>[]};
const widgets = {'.tags':{}, '.list':{}, '.view':view, '[data-blind]':{classList:{toggle(){}}}};
const root = {querySelector:q=>widgets[q]||{}, querySelectorAll:()=>[]};
const toggle = {};
const document = {
    documentElement:{dataset:{}},
    getElementById:id=>({cmp:root, vctl:controls, data:{textContent:raw}}[id]||{}),
    querySelector:q=>q==='[data-theme-toggle]'?toggle:{dataset:{t:'cmp'}},
    querySelectorAll:()=>[], addEventListener(){}
};
"""
    post = r"""
return {toggle(){toggle.onclick();return document.documentElement.dataset.theme}};
}
const dark = openReport(true);
assert.equal(dark.toggle(), 'light');
assert.equal(dark.toggle(), 'dark');
const light = openReport(false);
assert.equal(light.toggle(), 'dark');
assert.equal(light.toggle(), 'light');
"""
    subprocess.run(["node", "-"], input=f"const raw={json.dumps(data)};\n" + pre + script + post,
                   text=True, check=True)
