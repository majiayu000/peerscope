"""The generated split viewer must compare original pixels without resampling."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js to run the embedded viewer")
def test_split_uses_native_media_dimensions_and_waits_for_metadata(tmp_path):
    # Generate the shipping viewer through the public CLI.
    (tmp_path / "report.json").write_text(json.dumps({"samples": [{"id": "scene"}]}), encoding="utf-8")
    subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], check=True)
    page = (tmp_path / "report.html").read_text(encoding="utf-8")
    data, script = re.findall(r"<script[^>]*>(.*?)</script>", page, flags=re.S)
    pre = """
const location = {hash:''}, window = {addEventListener(){}};
const document = {
  getElementById: id => id==='data' ? {textContent:raw} : id==='cmp' ? null : {},
  querySelector: () => ({dataset:{}}), querySelectorAll: () => [], addEventListener(){}
};
"""
    post = r"""
const assert = require('node:assert/strict');
function draw(front, back) {
    const media = [front,back].filter(Boolean);
    const wrap = {style:{}, get offsetWidth(){return parseInt(this.style.width)}};
    const nodes = {'.split':wrap, '.div':{style:{}}, '.rl':{style:{}},
                   '.layer.top':{style:{}, querySelector:()=>front},
                   '.layer.base':{style:{}, querySelector:()=>back}};
    setupSplit({querySelector:q=>nodes[q], querySelectorAll(q){
        if(q==='.split img')return media.filter(m=>'naturalWidth' in m);
        if(q==='.split video')return media.filter(m=>'videoWidth' in m);
        return media;
    }});
    return {box:()=>[wrap.style.width,wrap.style.height], divider:()=>nodes['.div'].style.left};
}
const image = {naturalWidth:120,naturalHeight:40,complete:true,style:{}};
const video = {videoWidth:0,videoHeight:0,style:{}};
const split = draw(image, video);
assert.deepEqual(split.box(), ['120px','40px'], 'the ready side sets the initial canvas');
video.videoWidth=60; video.videoHeight=90; video.onloadedmetadata();
assert.deepEqual(split.box(), ['120px','90px'], 'the canvas contains both native rectangles');
assert.equal(split.divider(),'60px', 'divider uses the common canvas');
for(const [m,w,h] of [[image,120,40],[video,60,90]]){
    assert.equal(parseInt(m.style.width||w),w);
    assert.equal(parseInt(m.style.height||h),h);
}
assert.deepEqual(draw(image, null).box(), ['120px','40px'], 'right source missing');
assert.deepEqual(draw(null, video).box(), ['60px','90px'], 'left source missing');
"""
    subprocess.run(["node", "-"], input=f"const raw={json.dumps(data)};\n" + pre + script + post,
                   text=True, check=True)
