"""Exercise stale shared report links against a regenerated, offline report."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js to run the embedded viewer")
@pytest.mark.parametrize("case", ["valid", "removed", "blank", "navigation"])
def test_removed_report_tab_falls_back_to_first_remaining_tab(tmp_path, case):
    for name in ("00-README.md", "01-competitor-research.md", "04-growth.md"):
        (tmp_path / name).write_text("# " + name, encoding="utf-8")
    page_path = tmp_path / "report.html"
    subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], check=True)
    old_page = page_path.read_text(encoding="utf-8")
    stale_id = re.findall(r'<button data-t="([^"]+)"', old_page)[-1]
    (tmp_path / "04-growth.md").unlink()
    subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], check=True)
    page = page_path.read_text(encoding="utf-8")
    tab_ids = re.findall(r'<button data-t="([^"]+)"', page)
    section_ids = re.findall(r'<section class="tab" id="([^"]+)"', page)
    assert len(tab_ids) == 2 and tab_ids == section_ids and stale_id not in tab_ids
    data, script = re.findall(r"<script[^>]*>(.*?)</script>", page, flags=re.S)
    pre = r"""
const assert = require('node:assert/strict');
function openReport(hash){
const location={hash};
const history={replaceState:(_,__,fragment)=>{location.hash=fragment}};
let changed;
const window={addEventListener:(event,fn)=>{if(event==='hashchange')changed=fn}};
function node(id){
  return {id,dataset:{t:id},on:false,classList:{toggle(_,value){this.node.on=value}}};
}
const buttons=navIds.map(node), sections=sectionIds.map(node);
for (const n of [...buttons,...sections]) n.classList.node=n;
const close={}, theme={};
const document={
  getElementById:id=>({data:{textContent:raw},lb:close}[id]||null),
  querySelector:q=>q==='nav button'?buttons[0]:theme,
  querySelectorAll:q=>q==='nav button'?buttons:q==='.tab'?sections:[],
  addEventListener(){}
};
"""
    post = r"""
return {
  selected:()=>st.tab,
  visible:()=>sections.filter(s=>s.on).map(s=>s.id),
  active:()=>buttons.filter(b=>b.on).map(b=>b.id),
  zoom:()=>st.zoom,
  click:id=>buttons.find(b=>b.id===id).onclick(),
  navigate:fragment=>{location.hash=fragment;changed()},
  hash:()=>location.hash
};
}
const first=navIds[0], second=navIds[1];
if (testCase==='valid') {
  const valid=openReport('#tab='+second+'&zoom=2');
  assert.equal(valid.selected(),second);
  assert.deepEqual(valid.visible(),[second]);
  assert.deepEqual(valid.active(),[second]);
  assert.equal(valid.zoom(),2);
  valid.click(first);
  assert.deepEqual(valid.visible(),[first]);
  assert.match(valid.hash(),new RegExp('(?:#|&)tab='+first+'(?:&|$)'));
  assert.deepEqual(openReport(valid.hash()).visible(),[first]);
  assert.deepEqual(openReport('#zoom=2').visible(),[first]);
} else if (testCase==='removed') {
  const stale=openReport('#tab='+staleId+'&zoom=2');
  assert.deepEqual(stale.visible(),[first]);
  assert.deepEqual(stale.active(),[first]);
  assert.equal(stale.selected(),first);
  assert.equal(stale.zoom(),2);
} else if (testCase==='blank') {
  assert.deepEqual(openReport('#tab=').visible(),[first]);
} else if (testCase==='navigation') {
  const opened=openReport('#tab='+second);
  opened.navigate('#tab='+staleId+'&zoom=3');
  assert.deepEqual(opened.visible(),[first]);
  assert.equal(opened.zoom(),3);
}
"""
    proc = subprocess.run(
        ["node", "-"],
        input=(f"const raw={json.dumps(data)},navIds={json.dumps(tab_ids)},"
               f"sectionIds={json.dumps(section_ids)},staleId={json.dumps(stale_id)},"
               f"testCase={json.dumps(case)};\n"
               + pre + script + post),
        text=True, capture_output=True,
    )
    assert proc.returncode == 0, proc.stderr
