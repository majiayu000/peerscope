"""Keyboard and pointer users must operate the same divider in the exported report."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js to run the embedded viewer")
def test_divider_focus_keys_and_pointer_share_state(tmp_path):
    (tmp_path / "report.json").write_text(json.dumps({"samples": [{"id": "scene"}]}), encoding="utf-8")
    subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], check=True)
    page = (tmp_path / "report.html").read_text(encoding="utf-8")
    data, script = re.findall(r"<script[^>]*>(.*?)</script>", page, flags=re.S)
    pre = r"""
const assert = require('node:assert/strict');
const location = {hash:'#split=60'};
const history = {replaceState(_, __, hash){location.hash=hash}};
const window = {addEventListener(){}};
const divider = {style:{},setPointerCapture(){}};
const wrap = {style:{},offsetWidth:200,getBoundingClientRect:()=>({left:0,width:200})};
const nodes = {'.split':wrap,'.div':divider,'.rl':{style:{}},'.layer.top':{style:{}}};
const view = {querySelector:q=>nodes[q],querySelectorAll:()=>[]};
const widgets = {'.tags':{},'.list':{},'.view':view,'[data-blind]':{classList:{toggle(){}}}};
const root = {querySelector:q=>widgets[q]||{},querySelectorAll:()=>[]};
const document = {
    getElementById:id=>({cmp:root,vctl:{style:{}},data:{textContent:raw}}[id]||{}),
    querySelector:()=>({dataset:{t:'cmp'}}),querySelectorAll:()=>[],addEventListener(){}
};
"""
    post = r"""
const markup = view.innerHTML.match(/<div class="div"[^>]*>/)[0];
for(const attr of ['role="slider"', 'tabindex="0"', 'aria-valuemin="0"', 'aria-valuemax="100"'])
    assert.ok(markup.includes(attr),attr);
assert.match(markup,/aria-label="[^"]+"/);
assert.equal(divider.ariaValueNow,'60','restores the value before media metadata loads');
function press(key, expected){
    let handled=false;
    divider.onkeydown({key,preventDefault(){handled=true}});
    assert.equal(handled,true);
    assert.equal(divider.ariaValueNow,String(expected));
    assert.equal(divider.style.left,expected*2+'px');
    assert.equal(new URLSearchParams(location.hash.slice(1)).get('split'),String(expected));
}
press('ArrowRight',62);press('ArrowLeft',60);
press('Home',0);press('ArrowLeft',0);
press('End',100);press('ArrowRight',100);
divider.onkeydown({key:'Tab',preventDefault(){assert.fail('Tab must leave the control')}});
divider.onpointerdown({pointerId:1});divider.onpointermove({clientX:40});divider.onpointerup();
assert.equal(divider.ariaValueNow,'20');
press('ArrowRight',22);
"""
    subprocess.run(["node", "-"], input=f"const raw={json.dumps(data)};\n" + pre + script + post,
                   text=True, check=True)
