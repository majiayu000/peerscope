"""Exercise the generated vote buttons and export with synthetic samples."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/peerscope/scripts/build_report.py"


pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js to run the embedded viewer")


def vote_export(tmp_path, manifest, post):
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
    result = subprocess.run(["node", "-"], input=f"const raw={json.dumps(data)};\n" + pre + script + post,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)["votes"]


@pytest.mark.parametrize("sample, variant", [("s1", "A | B"), ("s|2", "原版"), ("plain", "base")])
def test_blind_vote_identity_and_replacement(tmp_path, sample, variant):
    (tmp_path / "clip.png").write_bytes(b"synthetic")
    manifest = {"samples": [{"id": sample, "input": {}, "variants": [{"name": variant, "src": "clip.png"}]}]}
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
    assert vote_export(tmp_path, manifest, post) == [
        {"sample": sample, "blind_label": "方案 A", "variant": variant, "vote": "差"}
    ]


def test_blind_votes_exclude_invalid_and_unavailable_outputs(tmp_path):
    (tmp_path / "clip.png").write_bytes(b"synthetic")
    manifest = {"samples": [{
        "id": "trial", "input": {"src": "clip.png"}, "invalid": ["wrong-size"],
        "variants": [
            {"name": "available", "src": "clip.png"},
            {"name": "wrong-size", "src": "clip.png"},
            {"name": "absent-file", "src": "absent.png"},
            {"name": "no-source"},
            {"name": "marked-missing", "src": "clip.png", "missing": True},
        ],
    }]}
    post = r"""
const assert = require('node:assert/strict');
assert.match(view.innerHTML, /规格不合格/);
assert.match(view.innerHTML, /缺失媒体/);
assert.equal(buttons.length, 3);
buttons[0].onclick();
download.onclick();
process.stdout.write(output);
"""
    votes = vote_export(tmp_path, manifest, post)
    assert [(row["sample"], row["variant"], row["vote"]) for row in votes] == [
        ("trial", "available", "好")
    ]


def test_blind_missing_paths_stay_hidden_until_unblinding(tmp_path):
    (tmp_path / "ModelSouth").mkdir()
    (tmp_path / "ModelSouth" / "output.png").write_bytes(b"synthetic")
    manifest = {"samples": [{
        "id": "s1", "input": {},
        "variants": [{"name": "Model North", "src": "ModelNorth/result.png"},
                     {"name": "Model South", "src": "ModelSouth/output.png", "missing": True}],
    }]}
    post = r"""
const assert = require('node:assert/strict');
const sources = S[0].variants.map(it => it.src);
for(const mode of ['grid', 'split']){
    // The split view reads element dimensions only for available media.
    view.querySelector = () => ({querySelector: () => null});
    st.mode = mode;
    st.a = 1; st.b = 2;
    for(const blind of [1, 0, 1]){
        st.blind = blind; renderCompare();
        const placeholders = [...view.innerHTML.matchAll(/<div class="miss">([^<]*)<\/div>/g)].map(m => m[1]);
        assert.ok(placeholders.length >= 2);
        for(const src of sources){
            assert.equal(view.innerHTML.includes(src), !blind, mode + ': ' + src);
        }
        if(blind)assert.ok(placeholders.every(text => text === '缺失媒体'));
    }
}
download.onclick();
process.stdout.write(output);
"""
    assert vote_export(tmp_path, manifest, post) == []


def test_blind_votes_require_an_unambiguous_variant_name_per_sample(tmp_path):
    variants = []
    # Different sources may claim the same name. Anonymous outputs are still
    # viewable, but a vote for them cannot be attributed after unblinding.
    for i, name in enumerate(["Twin", "Twin", None, "", "  ", 4, "Only", "only"]):
        src = f"output-{i}.svg"
        (tmp_path / src).write_text(f'<svg xmlns="http://www.w3.org/2000/svg"><text>{i}</text></svg>')
        variants.append({"src": src} if name is None else {"src": src, "name": name})
    samples = [{"id": "one", "variants": variants},
               {"id": "two", "variants": [{"name": "Twin", "src": "output-0.svg"}]}]
    post = r"""
const assert = require('node:assert/strict');
function chooseAll(){
    const indices=buttons.filter(b=>b.dataset.grade==='好').map(b=>b.dataset.v);
    for(const i of indices)buttons.find(b=>b.dataset.v===i&&b.dataset.grade==='好').onclick();
    return indices.length;
}
assert.equal(chooseAll(),2);
assert.equal((view.innerHTML.match(/不可评分/g)||[]).length,6);
st.s='two';renderCompare();
assert.equal(chooseAll(),1);
download.onclick();process.stdout.write(output);
"""
    votes = vote_export(tmp_path, {"samples": samples}, post)
    assert sorted((v["sample"], v["variant"]) for v in votes) == [
        ("one", "Only"), ("one", "only"), ("two", "Twin"),
    ]
