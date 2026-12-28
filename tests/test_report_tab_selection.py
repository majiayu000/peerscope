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
@pytest.mark.parametrize("case", ["valid", "removed", "blank", "navigation", "insert_before",
                                   "remove_before", "remove_middle", "legacy", "hash_reset"])
def test_shared_report_tab_navigation(tmp_path, case):
    for name in ("00-README.md", "01-competitor-research.md", "04-growth.md"):
        (tmp_path / name).write_text("# " + name, encoding="utf-8")
    page_path = tmp_path / "report.html"
    subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], check=True)
    old_page = page_path.read_text(encoding="utf-8")
    old_ids = re.findall(r'<button data-t="([^"]+)"', old_page)
    if case == "insert_before":
        (tmp_path / "03-catchup-ledger.md").write_text("# Ledger", encoding="utf-8")
    elif case in ("remove_before", "remove_middle", "legacy"):
        (tmp_path / "01-competitor-research.md").unlink()
    else:
        (tmp_path / "04-growth.md").unlink()
    if case == "hash_reset":
        (tmp_path / "report.json").write_text(json.dumps({"samples": [
            {"id": "one", "tags": ["surface"]}, {"id": "two", "tags": ["quality"]},
        ]}), encoding="utf-8")
    if case == "legacy":
        (tmp_path / "report.json").write_text(json.dumps({"samples": [{"id": "fixture", "input": {}}]}),
                                              encoding="utf-8")
    subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], check=True)
    page = page_path.read_text(encoding="utf-8")
    tab_ids = re.findall(r'<button data-t="([^"]+)"', page)
    section_ids = re.findall(r'<section class="tab" id="([^"]+)"', page)
    assert tab_ids == section_ids and len(old_ids) == 3
    assert len(tab_ids) == {"insert_before": 4, "legacy": 3, "hash_reset": 3}.get(case, 2)
    data, script = re.findall(r"<script[^>]*>(.*?)</script>", page, flags=re.S)
    pre = r"""
const assert = require('node:assert/strict');
function openReport(hash, nav=navIds, panels=sectionIds){
const location={hash};
const history={replaceState:(_,__,fragment)=>{location.hash=fragment}};
let changed;
const window={addEventListener:(event,fn)=>{if(event==='hashchange')changed=fn}};
function node(id){
  return {id,dataset:{t:id},on:false,classList:{toggle(_,value){this.node.on=value}}};
}
const buttons=nav.map(node), sections=panels.map(node);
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
  state:()=>JSON.parse(JSON.stringify(st)),
  visibleRows:()=>visible().map(row=>row.id),
  visible:()=>sections.filter(s=>s.on).map(s=>s.id),
  active:()=>buttons.filter(b=>b.on).map(b=>b.id),
  zoom:()=>st.zoom,
  click:id=>buttons.find(b=>b.id===id).onclick(),
  navigate:fragment=>{location.hash=fragment;changed()},
  hash:()=>location.hash
};
}
const first=navIds[0], second=navIds[1], staleId=oldIds[2];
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
} else if (testCase==='insert_before' || testCase==='remove_before' || testCase==='remove_middle') {
  // Open the URL the previous report actually generates for this document.
  const old=openReport('#zoom=2',oldIds,oldIds);
  old.click(oldIds[testCase==='remove_middle'?1:2]);
  const updated=openReport(old.hash());
  const expected=testCase==='remove_middle'?first:navIds.at(-1);
  assert.deepEqual(updated.visible(),[expected]);
  assert.deepEqual(updated.active(),[expected]);
  assert.equal(updated.zoom(),2);
} else if (testCase==='legacy') {
  const legacy=openReport('#tab=t1&zoom=3');
  assert.equal(first,'cmp');
  assert.deepEqual(legacy.visible(),[navIds[2]]);
  assert.equal(legacy.zoom(),3);
  legacy.navigate('#tab=t0');
  assert.deepEqual(legacy.visible(),[second]);
  for (const absent of ['t2','t01','t1.5','t-1']) {
    legacy.navigate('#tab='+absent);
    assert.deepEqual(legacy.visible(),[first]);
  }
} else if (testCase==='hash_reset') {
  const start='#tab=research&tag=quality&s=two&mode=grid&zoom=4&split=88&blind=1&a=1&b=0';
  const opened=openReport(start);
  assert.deepEqual(opened.visibleRows(),['two']);
  assert.equal(opened.state().blind,1);
  for (const fragment of ['#tab=cmp','','#tag=surface',start]) {
    opened.navigate(fragment);
    const fresh=openReport(fragment);
    assert.deepEqual(opened.visibleRows(),fresh.visibleRows());
    assert.deepEqual(opened.state(),fresh.state());
    assert.deepEqual(opened.active(),fresh.active());
  }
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
               f"sectionIds={json.dumps(section_ids)},oldIds={json.dumps(old_ids)},"
               f"testCase={json.dumps(case)};\n"
               + pre + script + post),
        text=True, capture_output=True,
    )
    assert proc.returncode == 0, proc.stderr
