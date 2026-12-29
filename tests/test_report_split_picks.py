"""Split-view selections should survive navigation through an input-only sample."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js to run the embedded viewer")
def test_split_picks_survive_sparse_samples_and_stale_links(tmp_path):
    for name in ("Input", "Alpha", "Beta"):
        (tmp_path / f"{name}.png").touch()
    source = {"label": "Input", "src": "Input.png"}
    samples = [{"id": "full", "input": source, "variants": [
        {"name": name, "src": f"{name}.png"} for name in ("Alpha", "Beta")
    ]}, {"id": "sparse", "input": source}]
    samples.append({**samples[0], "id": "s02"})
    guide = (SCRIPT.parents[1] / "examples/quality-compare-page.md").read_text(encoding="utf-8")
    [guide_hash] = re.findall(r"`report\.html(#[^`]+)`", guide)
    (tmp_path / "report.json").write_text(json.dumps({"samples": samples}), encoding="utf-8")
    subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], check=True)
    page = (tmp_path / "report.html").read_text(encoding="utf-8")
    data, script = re.findall(r"<script[^>]*>(.*?)</script>", page, flags=re.S)
    pre = r"""
const assert = require('node:assert/strict');
function openReport(hash=''){
const location={hash}, window={addEventListener(){}};
const history={replaceState(_,__,fragment){location.hash=fragment}};
const samples=JSON.parse(raw).samples.map(s=>({dataset:{s:s.id}}));
const picks=['a','b'].map(pick=>({dataset:{pick}}));
const view={querySelector:()=>({style:{}}),querySelectorAll:q=>q==='[data-pick]'?picks:[]};
const widgets={'.list':{},'.tags':{},'.view':view,'[data-blind]':{classList:{toggle(){}}}};
const root={querySelector:q=>widgets[q]||{},querySelectorAll:q=>q==='[data-s]'?samples:[]};
const document={
    getElementById:id=>({cmp:root,data:{textContent:raw},vctl:{style:{}}}[id]||{}),
    querySelector:()=>({dataset:{t:'cmp'}}),querySelectorAll:()=>[],addEventListener(){}
};
"""
    post = r"""
return {
    sample(id){samples.find(b=>b.dataset.s===id).onclick()},
    pick(side,index){const sel=picks.find(p=>p.dataset.pick===side);sel.value=String(index);sel.onchange()},
    selected(){
        const names=[...view.innerHTML.matchAll(/<option value="\d+" selected>([^<]*)</g)].map(m=>m[1]);
        const src=layer=>view.innerHTML.match(new RegExp('<div class="layer '+layer+'"><img [^>]*src="([^"]+)"'))[1];
        assert.deepEqual([src('top'),src('base')],names.map(name=>name+'.png'),'media must match both menus');
        return names;
    },
    get hash(){return location.hash},
    get id(){return st.s}
};
}
const example=openReport(guideHash);
assert.equal(example.id,'s02');
assert.deepEqual(example.selected(),['Alpha','Beta']);
const viewer=openReport();
assert.deepEqual(viewer.selected(),['Input','Alpha']);
viewer.sample('sparse');
assert.deepEqual(viewer.selected(),['Input','Input']);
viewer.sample('full');
assert.deepEqual(viewer.selected(),['Input','Alpha'],'do not silently compare the input against itself');
viewer.pick('a',2); viewer.pick('b',0);
viewer.sample('sparse');
const restored=openReport(viewer.hash);
assert.deepEqual(restored.selected(),['Input','Input']);
restored.sample('full');
assert.deepEqual(restored.selected(),['Beta','Input'],'preserve an explicit reversed pair across reload');
assert.deepEqual(openReport('#a=1&b=1').selected(),['Alpha','Alpha'],'same-source picks remain intentional');
for(const hash of ['#a=-1&b=1.5','#a=oops&b=99']){
    assert.deepEqual(openReport(hash).selected(),['Input','Alpha'],'invalid picks use side-specific defaults');
}
"""
    subprocess.run(["node", "-"], input=f"const raw={json.dumps(data)},guideHash={json.dumps(guide_hash)};\n" + pre + script + post,
                   text=True, check=True)
