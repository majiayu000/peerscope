#!/usr/bin/env python3
"""Build a single-page report.html for a peerscope round.

Usage:
  build_report.py <round_dir> [--copy-media] [--title TEXT]

Reads (all optional except 00-README.md):
  00-README.md, 01-competitor-research.md, 03-catchup-ledger.md, 04-growth.md  -> rendered tabs
  eval/perf/SUMMARY.md                                                       -> perf tab
  report.json                                                                -> media compare tab

report.json schema:
{
  "title": "…",
  "metrics_help": {"LPIPS": "越低越好；…"},
  "samples": [
    {"id": "s01", "title": "夜景人像", "tags": ["夜景", "人脸", "有真值"],
     "fps": 30,
     "input":    {"label": "原始输入", "src": "media/s01/input.mp4", "res": "854x480"},
     "variants": [{"name": "我方", "src": "media/s01/ours.mp4", "res": "1920x1080", "note": ""},
                  {"name": "Topaz", "src": "…", "res": "1920x1080"}],
     "rank": {"我方": 1, "Topaz": 2}, "verdict": "…", "invalid": ["FlashVSR"]}
  ]
}
Sample IDs must be unique, nonblank strings. Media paths are relative to the round dir. --copy-media copies them into report_assets/ so the
page works offline when moved. The page: one page for all samples; multi-tag filter; input pinned
first; 2-up split slider at 100% pixels with draggable divider; N-up grid; synced play / seek /
frame-step / zoom; in-page lightbox; blind mode (hidden names, seeded shuffle, GSB votes export);
URL keeps state (#tab, tags, s, mode, zoom, split, blind); fixed-size boxes so layout never jumps.
"""
import argparse
import filecmp
import html
import json
import math
import pathlib
import re
import shutil
import sys
from urllib.request import pathname2url

# These IDs are part of shared URLs; they must not depend on which files exist.
MD_FILES = [
    ("overview", "结论", "00-README.md"),
    ("research", "竞品调研", "01-competitor-research.md"),
    ("catchup", "追赶台账", "03-catchup-ledger.md"),
    ("growth", "增长", "04-growth.md"),
    ("performance", "性能", "eval/perf/SUMMARY.md"),
]


def inline(s: str, link_dir: str = "") -> str:
    s = html.escape(s)
    prefix = "\x00C"
    while prefix in s:
        prefix += "C"
    spans = []

    # Match whole backtick runs of equal length. Shorter or longer runs
    # inside a matched span are literal code, as are unmatched openers.
    runs = list(re.finditer(r"`+", s))
    next_run, closing = {}, {}
    for i in range(len(runs) - 1, -1, -1):
        size = runs[i].end() - runs[i].start()
        if size in next_run:
            closing[i] = next_run[size]
        next_run[size] = i
    pieces, start, i = [], 0, 0
    while i < len(runs):
        if (end := closing.get(i)) is None:
            i += 1
            continue
        code = s[runs[i].end():runs[end].start()]
        # Markdown permits padding one space at either end around a literal backtick.
        if code.startswith(" ") and code.endswith(" ") and code.strip(" "):
            code = code[1:-1]
        pieces.extend((s[start:runs[i].start()], f"{prefix}{len(spans)};"))
        spans.append(code)
        start, i = runs[end].end(), end + 1
    pieces.append(s[start:])
    s = "".join(pieces)
    urls = []

    # Scan balanced parentheses in a literal citation destination rather
    # than treating the first closing parenthesis as the end of the link.
    # Format the visible label, not the URL.
    pieces, start = [], 0
    for match in re.finditer(r"\[([^\]]+)\]\(", s):
        if match.start() < start:
            continue
        depth = 0
        for end in range(match.end(), len(s)):
            c = s[end]
            if c.isspace():
                break
            if c == "(":
                depth += 1
            elif c == ")":
                if depth:
                    depth -= 1
                else:
                    if end > match.end():
                        href = s[match.end():end]
                        # Nested Markdown tabs move to the root report. Keep
                        # path-relative evidence links anchored to their source.
                        if link_dir and not re.match(r"(?:[A-Za-z][A-Za-z0-9+.-]*:|[/#?])", href):
                            href = f"{link_dir}/{href}"
                        urls.append(href)
                        pieces.append(s[start:match.start()])
                        pieces.append(f'<a href="{prefix}U{len(urls) - 1};" target="_blank" rel="noopener">{match[1]}</a>')
                        start = end + 1
                    break
    pieces.append(s[start:])
    s = "".join(pieces)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\[(E[0-5]|D[0-4])\]", r'<span class="ev ev-\1">\1</span>', s)
    for word, cls in (("优势", "win"), ("持平", "tie"), ("缺口", "gap"), ("不可验证", "na"), ("不可比", "na")):
        s = s.replace(word, f'<span class="v v-{cls}">{word}</span>')
    s = re.sub(re.escape(prefix) + r"U(\d+);", lambda m: urls[int(m[1])], s)
    return re.sub(re.escape(prefix) + r"(\d+);", lambda m: f"<code>{spans[int(m[1])]}</code>", s)


def table_cells(line: str) -> list[str]:
    """Split a leading-pipe row, preserving empty cells and escaped pipes."""
    parts = line.strip()[1:].split("|")
    cells, current = [], []
    for part in parts[:-1]:
        # Only backslashes immediately before a pipe affect the boundary.
        text = part.rstrip("\\")
        pairs, escaped = divmod(len(part) - len(text), 2)
        current.append(text + "\\" * pairs)
        if escaped:
            current.append("|")
        else:
            cells.append("".join(current))
            current.clear()
    # An unescaped closing pipe already ended the final cell.
    if current or parts[-1] or not cells:
        cells.append("".join(current) + parts[-1])
    return cells


FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")


def md_to_html(md: str, link_dir: str = "") -> str:
    out, lines, i = [], md.splitlines(), 0
    fence = None
    fence_indent = 0
    while i < len(lines):
        ln = lines[i]
        match = FENCE.match(ln)
        if fence is not None:
            if match and match[1].startswith(fence) and not match[2].strip(" \t"):
                out.append("</pre>")
                fence = None
            else:
                leading = len(ln) - len(ln.lstrip(" "))
                out.append(html.escape(ln[min(fence_indent, leading):]))
            i += 1
            continue
        if match and (match[1][0] != "`" or "`" not in match[2]):
            fence = match[1]
            fence_indent = match.start(1)
            out.append("<pre>")
            i += 1
            continue
        if re.match(r"^\s*<!--", ln):
            while i < len(lines) and "-->" not in lines[i]:
                i += 1
            i += 1
            continue
        m = re.match(r"^(#{1,4})\s+(.*)", ln)
        if m:
            lvl = len(m.group(1)) + 1
            heading = re.sub(r"(?:^|[ \t]+)#+[ \t]*$", "", m.group(2))
            out.append(f"<h{lvl}>{inline(heading, link_dir)}</h{lvl}>")
            i += 1
            continue
        if ln.strip().startswith("|"):
            head = table_cells(ln)
            i += 1
            out.append('<div class="tw"><table><thead><tr>' + "".join(f"<th>{inline(c.strip(), link_dir)}</th>" for c in head) + "</tr></thead><tbody>")
            first = True
            # Parse and render one body row at a time. Only the immediate
            # successor to the header can define alignment.
            while i < len(lines) and lines[i].strip().startswith("|"):
                r = table_cells(lines[i])
                i += 1
                alignment = (first and len(r) == len(head)
                             and all(re.fullmatch(r"\s*:?-{3,}:?\s*", c) for c in r))
                first = False
                if not alignment:
                    out.append("<tr>" + "".join(f"<td>{inline(c.strip(), link_dir)}</td>" for c in r) + "</tr>")
            out.append("</tbody></table></div>")
            continue
        if re.match(r"^\s*[-*]\s+", ln):
            out.append("<ul>")
            while i < len(lines) and re.match(r"^\s*[-*]\s+", lines[i]):
                item = re.sub(r"^\s*[-*]\s+", "", lines[i])
                out.append(f"<li>{inline(item, link_dir)}</li>")
                i += 1
            out.append("</ul>")
            continue
        if ln.strip():
            out.append(f"<p>{inline(ln.strip(), link_dir)}</p>")
        i += 1
    if fence is not None:
        out.append("</pre>")
    return "\n".join(out)


def copy_media(rdir: pathlib.Path, data: dict) -> None:
    dst_root = rdir / "report_assets"
    for s in data.get("samples", []):
        for item in [s.get("input")] + list(s.get("variants", [])):
            if not item or not item.get("src") or re.match(r"^https?://", item["src"]):
                continue
            src = (rdir / item["src"]).resolve()
            if not src.is_file():
                item["missing"] = True
                continue
            dst = dst_root / s["id"] / src.name
            dst.parent.mkdir(parents=True, exist_ok=True)
            # Different variants can use the same filename, and a rerun can
            # bring new bytes. Reuse only an identical copy, never a stale one.
            suffix = 2
            while dst.exists() and not filecmp.cmp(src, dst, shallow=False):
                dst = dst.with_name(f"{src.stem}-{suffix}{src.suffix}")
                suffix += 1
            if not dst.exists():
                shutil.copy2(src, dst)
            item["src"] = str(dst.relative_to(rdir))


def prepare_media_urls(rdir: pathlib.Path, data: dict) -> None:
    for s in data.get("samples", []):
        for item in [s.get("input")] + list(s.get("variants", [])):
            if item and item.get("src") and not re.match(r"^https?://", item["src"]):
                item["missing"] = item.get("missing") or not (rdir / item["src"]).is_file()
                if not item["missing"]:
                    # A literal filename such as "take#2.mp4" is not a URL.
                    item["src"] = pathname2url(item["src"])


CSS = r"""
:root{--bg:#fbfbfa;--fg:#1d1d1f;--mut:#6b6b70;--line:#e3e3e0;--card:#fff;--acc:#2f6feb;--win:#1a7f37;--gap:#c62828;--tie:#8a6d00;--na:#6b6b70;--chip:#f0f0ee}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#141416;--fg:#ececee;--mut:#9a9aa2;--line:#2c2c30;--card:#1c1c20;--acc:#6ea8ff;--win:#4cc26b;--gap:#ff6b6b;--tie:#e0b84a;--na:#9a9aa2;--chip:#26262b}}
:root[data-theme=dark]{--bg:#141416;--fg:#ececee;--mut:#9a9aa2;--line:#2c2c30;--card:#1c1c20;--acc:#6ea8ff;--win:#4cc26b;--gap:#ff6b6b;--tie:#e0b84a;--na:#9a9aa2;--chip:#26262b}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.6 -apple-system,"PingFang SC","Noto Sans SC",system-ui,sans-serif}
header{position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--line);padding:10px 16px;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
header h1{font-size:17px;font-weight:600;margin:0 12px 0 0}nav button{border:0;background:none;color:var(--mut);padding:6px 10px;border-radius:6px;cursor:pointer;font:inherit}
nav button.on{background:var(--chip);color:var(--fg)}main{max-width:1500px;margin:0 auto;padding:16px}
.tab{display:none}.tab.on{display:block}h2{font-size:20px;font-weight:600}h3{font-size:17px;font-weight:600}h4,h5{font-size:15px;font-weight:600}
.tw{overflow-x:auto;margin:12px 0}table{border-collapse:collapse;font-size:14px;min-width:100%}th,td{border:1px solid var(--line);padding:6px 9px;text-align:left;vertical-align:top}th{background:var(--chip);font-weight:600;position:sticky;top:0}
code,pre{font-family:ui-monospace,Menlo,monospace;font-size:13px}pre{background:var(--chip);padding:10px;border-radius:6px;overflow:auto}
.ev{font-size:11px;padding:0 5px;border-radius:4px;border:1px solid var(--line);color:var(--mut);white-space:nowrap}
.v{font-weight:600}.v-win{color:var(--win)}.v-gap{color:var(--gap)}.v-tie{color:var(--tie)}.v-na{color:var(--na)}
.bar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:8px 0}.chip{border:1px solid var(--line);background:var(--card);color:var(--fg);border-radius:999px;padding:3px 11px;cursor:pointer;font:inherit;font-size:13px}
.chip.on,.ctl.on{background:var(--acc);border-color:var(--acc);color:#fff}.ctl{border:1px solid var(--line);background:var(--card);color:var(--fg);border-radius:6px;padding:4px 10px;cursor:pointer;font:inherit;font-size:13px}
.layout{display:grid;grid-template-columns:240px 1fr;gap:16px}@media (max-width:820px){.layout{grid-template-columns:1fr}}
.list{max-height:78vh;overflow:auto;border:1px solid var(--line);border-radius:8px;background:var(--card)}.list div{padding:7px 10px;border-bottom:1px solid var(--line);cursor:pointer;font-size:14px}.list div.on{background:var(--chip);font-weight:600}
.list small{display:block;color:var(--mut);font-size:12px}
.meta{display:flex;gap:16px;flex-wrap:wrap;font-size:13px;color:var(--mut);margin:4px 0 8px}.meta b{color:var(--fg);font-weight:600}
.stage{position:relative;border:1px solid var(--line);border-radius:8px;background:#000;overflow:auto;height:68vh}
.split{position:relative;transform-origin:0 0}.split .layer{position:absolute;inset:0;background:#000}.split .layer.top{z-index:2}
.split img,.split video{display:block;max-width:none}.div{position:absolute;top:0;bottom:0;width:2px;background:#fff;z-index:3;cursor:ew-resize;box-shadow:0 0 0 1px #0006}
.div:focus-visible::after{outline:3px solid var(--acc);outline-offset:2px}
.div::after{content:"";position:absolute;top:50%;left:-9px;width:20px;height:20px;border-radius:50%;background:#fff;box-shadow:0 0 0 1px #0006}
.lab{position:absolute;top:6px;z-index:4;background:#000a;color:#fff;font-size:12px;padding:2px 7px;border-radius:4px}
.grid{display:grid;gap:8px}.cell{border:1px solid var(--line);border-radius:8px;overflow:hidden;background:var(--card)}.cell .box{background:#000;overflow:hidden;position:relative;aspect-ratio:var(--ar,16/9)}
.cell .box img,.cell .box video{width:100%;height:100%;object-fit:contain;cursor:zoom-in;transform-origin:var(--ox,50%) var(--oy,50%)}
.cell .cap{display:flex;justify-content:space-between;gap:8px;padding:5px 8px;font-size:13px}.cell .cap span{color:var(--mut)}
.bad{outline:2px solid var(--gap)}.miss{display:flex;align-items:center;justify-content:center;color:#ccc;height:100%;font-size:13px}
.lb{position:fixed;inset:0;background:#000e;z-index:20;display:none;overflow:auto}.lb.on{display:block}.lb img,.lb video{display:block;margin:auto;max-width:none}.lb .x{position:fixed;top:10px;right:14px;color:#fff;font-size:24px;cursor:pointer}
.vote{display:flex;gap:4px}.vote button{font-size:12px;padding:1px 7px}.vote button.on{background:var(--acc);color:#fff;border-color:var(--acc)}
.help{font-size:13px;color:var(--mut)}.help dt{font-weight:600;color:var(--fg)}
"""

JS = r"""
const D=JSON.parse(document.getElementById('data').textContent);const S=D.samples||[];
function readState(){return Object.assign({tab:document.querySelector('nav button')?.dataset.t||'',tags:[],s:S[0]?.id||'',mode:'split',zoom:1,split:50,blind:0,a:0,b:1},parseHash())}
let st=readState();
function parseHash(){const o={};location.hash.slice(1).split('&').forEach(kv=>{const[k,v]=kv.split('=');if(!k)return;let d;try{d=decodeURIComponent(v||'')}catch{return}if(k==='tag'){(o.tags??=[]).push(d);return}o[k]=k==='tags'?(d?d.split(','):[]):(['zoom','split','blind','a','b'].includes(k)?+d:d)});return o}
function save(){history.replaceState(null,'','#'+Object.entries(st).flatMap(([k,v])=>k==='tags'?(v.length?v.map(t=>'tag='+encodeURIComponent(t)):['tags=']):[k+'='+encodeURIComponent(v)]).join('&'))}
function tabs(){const buttons=[...document.querySelectorAll('nav button')];
// A regenerated report may no longer contain a tab referenced by a saved URL.
if(buttons.length&&!buttons.some(b=>b.dataset.t===st.tab)){
  // Old t0, t1, ... links counted Markdown tabs only, even with Compare first.
  const legacy=buttons.filter(b=>b.dataset.t!=='cmp').find((_,i)=>st.tab==='t'+i);
  st.tab=(legacy||buttons[0]).dataset.t;
}
buttons.forEach(b=>{b.classList.toggle('on',b.dataset.t===st.tab);b.onclick=()=>{st.tab=b.dataset.t;tabs();save()}});document.querySelectorAll('.tab').forEach(t=>t.classList.toggle('on',t.id===st.tab))}
function rng(seed){let x=seed>>>0||1;return()=>{x^=x<<13;x^=x>>>17;x^=x<<5;return(x>>>0)/4294967296}}
function hashStr(s){let h=2166136261;for(const c of s){h^=c.charCodeAt(0);h=Math.imul(h,16777619)}return h}
function items(s){let v=[...(s.variants||[])];if(st.blind){const r=rng(hashStr(s.id));v=v.map(x=>[r(),x]).sort((a,b)=>a[0]-b[0]).map(x=>x[1])}return[{...s.input,_input:1},...v]}
function label(it,i){return it._input?(it.label||'原始输入'):(st.blind?('方案 '+String.fromCharCode(64+i)):it.name)}
function isVid(src){return/\.(mp4|webm|mov|m4v)$/i.test((src||'').split(/[?#]/,1)[0])}
function media(it,cls){if(!it||!it.src||it.missing)return st.blind?'<div class="miss">缺失媒体</div>':`<div class="miss">缺失：${it&&it.src||''}</div>`;return isVid(it.src)?`<video class="${cls||''}" src="${it.src}" muted playsinline preload="metadata"></video>`:`<img class="${cls||''}" src="${it.src}" alt="">`}
function ar(s){const r=(s.input&&s.input.res||'16x9').split('x').map(Number);return r[0]&&r[1]?r[0]+'/'+r[1]:'16/9'}
const allTags=[...new Set(S.flatMap(s=>s.tags||[]))];
function visible(){return S.filter(s=>st.tags.every(t=>(s.tags||[]).includes(t)))}
function renderCompare(){const root=document.getElementById('cmp');if(!root)return;const vis=visible();const s=vis.find(x=>x.id===st.s)||vis[0];if(s)st.s=s.id;
root.querySelector('.tags').innerHTML=allTags.map(t=>`<button class="chip ${st.tags.includes(t)?'on':''}" data-tag="${t}">${t}</button>`).join('')+(st.tags.length?'<button type="button" class="ctl" data-clear-tags>清除全部标签筛选</button>':'')+`<span class="help">${vis.length}/${S.length} 个样本</span>`;
const clear=root.querySelector('[data-clear-tags]');if(clear)clear.onclick=()=>{st.tags=[];renderCompare();save()};
root.querySelectorAll('[data-tag]').forEach(b=>b.onclick=()=>{const t=b.dataset.tag;st.tags=st.tags.includes(t)?st.tags.filter(x=>x!==t):[...st.tags,t];renderCompare();save()});
root.querySelector('.list').innerHTML=vis.map(x=>`<div data-s="${x.id}" class="${x.id===st.s?'on':''}">${x.title||x.id}<small>${(x.tags||[]).join(' · ')}</small></div>`).join('');
root.querySelectorAll('[data-s]').forEach(d=>d.onclick=()=>{st.s=d.dataset.s;renderCompare();save()});
root.querySelectorAll('[data-mode]').forEach(b=>{b.classList.toggle('on',b.dataset.mode===st.mode);b.onclick=()=>{st.mode=b.dataset.mode;renderCompare();save()}});
root.querySelector('[data-blind]').classList.toggle('on',!!st.blind);
const view=root.querySelector('.view');
if(!s){
  view.querySelectorAll('video').forEach(v=>v.pause());
  view.innerHTML='<p class="help">没有符合筛选的样本</p>';
  document.getElementById('vctl').style.display='none';
  return;
}
const its=items(s);const inv=new Set(s.invalid||[]);
const meta=`<div class="meta"><span><b>${s.title||s.id}</b></span>${its.map((it,i)=>`<span>${label(it,i)}：<b>${it.res||'?'}</b>${inv.has(it.name)?' · <b style="color:var(--gap)">规格不合格</b>':''}</span>`).join('')}${s.verdict&&!st.blind?`<span>结论：<b>${s.verdict}</b></span>`:''}</div>`;
if(st.mode==='split'){
// A sample with fewer outputs needs a local fallback, not a new saved selection.
const pick=(index,fallback)=>Number.isInteger(index)&&index>=0&&index<its.length?index:Math.min(fallback,its.length-1);
const selected={a:pick(st.a,0),b:pick(st.b,1)};
const opt=(k)=>`<select class="ctl" data-pick="${k}">${its.map((it,i)=>`<option value="${i}" ${selected[k]===i?'selected':''}>${label(it,i)}</option>`).join('')}</select>`;
view.innerHTML=meta+`<div class="bar">左 ${opt('a')} 右 ${opt('b')}<span class="help">拖动白线或用左右方向键对比；100% 像素，滚动查看细节</span></div><div class="stage"><div class="split"><div class="layer base">${media(its[selected.b])}</div><div class="layer top">${media(its[selected.a])}</div><span class="lab" style="left:6px">${label(its[selected.a],selected.a)}</span><span class="lab rl">${label(its[selected.b],selected.b)}</span><div class="div" role="slider" tabindex="0" aria-label="左右拖动对比分界线" aria-valuemin="0" aria-valuemax="100"></div></div></div>`;
view.querySelectorAll('[data-pick]').forEach(sel=>sel.onchange=()=>{st[sel.dataset.pick]=+sel.value;renderCompare();save()});setupSplit(view,s)}
else{
const nameCounts=new Map();
if(st.blind)for(const v of s.variants||[])nameCounts.set(v.name,(nameCounts.get(v.name)||0)+1);
const n=its.length;const cols=n<=2?n:(n<=4?2:3);view.innerHTML=meta+`<div class="grid" style="grid-template-columns:repeat(${cols},1fr)">${its.map((it,i)=>`<div class="cell ${inv.has(it.name)?'bad':''}"><div class="box" style="--ar:${ar(s)}">${media(it,'g')}</div><div class="cap"><b>${label(it,i)}</b><span>${it.res||''}</span>${!it._input?vote(s,i,it,inv,nameCounts):''}</div></div>`).join('')}</div>`;
view.querySelectorAll('.box img,.box video').forEach(m=>{m.style.transform=`scale(${Math.max(1,st.zoom)})`;m.onclick=()=>lightbox(m.getAttribute('src'));m.onmousemove=e=>{const r=m.getBoundingClientRect();view.querySelectorAll('.box').forEach(b=>{b.style.setProperty('--ox',((e.clientX-r.left)/r.width*100)+'%');b.style.setProperty('--oy',((e.clientY-r.top)/r.height*100)+'%')})}});
view.querySelectorAll('[data-v]').forEach(b=>b.onclick=()=>{
  const i=Number(b.dataset.v);
  VOTES.set(voteKey(s,i),{sample:s.id,blind_label:label(its[i],i),variant:its[i].name,vote:b.dataset.grade});
  renderCompare();
})}
syncVideos(view,s)}
// Keep names and sample IDs as data, not as delimiter-separated fields.
const VOTES=new Map();
function voteKey(s,i){return JSON.stringify([s.id,i])}
function vote(s,i,it,invalid,nameCounts){
  if(!st.blind)return'';
  // Exported ballots identify an output by sample and name, not its shuffled index.
  if(!it.src||it.missing||invalid.has(it.name)||typeof it.name!=='string'||
     !it.name.trim()||nameCounts.get(it.name)!==1)return '<span>不可评分</span>';
  const cur=VOTES.get(voteKey(s,i))?.vote;
  return`<span class="vote">${['好','同','差'].map(g=>`<button class="ctl ${cur===g?'on':''}" data-v="${i}" data-grade="${g}">${g}</button>`).join('')}</span>`
}
function exportVotes(){const rows=[...VOTES.values()];const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify({exported_at:new Date().toISOString(),votes:rows},null,2)],{type:'application/json'}));a.download='blind-votes.json';a.click()}
function setupSplit(view){const wrap=view.querySelector('.split');const top=view.querySelector('.layer.top');const div=view.querySelector('.div');const rl=view.querySelector('.rl');
// Align at the same origin, but never resample one output to the other's size.
const mediaNodes=view.querySelectorAll('.split img,.split video');
function size(){let w=0,h=0;
for(const m of mediaNodes){w=Math.max(w,m.naturalWidth||m.videoWidth||0);h=Math.max(h,m.naturalHeight||m.videoHeight||0)}
if(!w||!h)return;
wrap.style.width=w+'px';wrap.style.height=h+'px';wrap.style.transform=`scale(${st.zoom})`;apply()}
function apply(){const w=wrap.offsetWidth;top.style.clipPath=`inset(0 ${100-st.split}% 0 0)`;div.style.left=(w*st.split/100)+'px';rl.style.left=(w*st.split/100+8)+'px'}
function setSplit(value){st.split=Number.isFinite(value)?Math.max(0,Math.min(100,value)):50;
div.ariaValueNow=String(Math.round(st.split))}
setSplit(st.split);
view.querySelectorAll('.split img').forEach(i=>i.complete?size():i.onload=size);view.querySelectorAll('.split video').forEach(v=>v.onloadedmetadata=size);size();
div.onkeydown=e=>{
  if(e.altKey||e.ctrlKey||e.metaKey)return;
  let next;
  switch(e.key){
    case 'ArrowLeft':case 'ArrowDown':next=st.split-2;break;
    case 'ArrowRight':case 'ArrowUp':next=st.split+2;break;
    case 'Home':next=0;break;
    case 'End':next=100;break;
    default:return;
  }
  e.preventDefault();setSplit(next);apply();save();
};
let drag=false;div.onpointerdown=e=>{drag=true;div.setPointerCapture(e.pointerId)};div.onpointerup=()=>{drag=false;save()};
div.onpointermove=e=>{if(!drag)return;const r=wrap.getBoundingClientRect();if(r.width){setSplit((e.clientX-r.left)/r.width*100);apply()}}}
function syncVideos(view,s){const vids=[...view.querySelectorAll('video')];const ctl=document.getElementById('vctl');ctl.style.display=vids.length?'flex':'none';if(!vids.length)return;const m=vids[0];const fps=s.fps||30;
const showTime=()=>{ctl.querySelector('.t').textContent=m.currentTime.toFixed(2)+'s'};showTime();
vids.forEach(v=>{v.loop=true});m.ontimeupdate=()=>{if(!view.contains(m))return;vids.slice(1).forEach(v=>{if(Math.abs(v.currentTime-m.currentTime)>0.05)v.currentTime=m.currentTime});showTime()};
ctl.querySelector('[data-c=play]').onclick=()=>{const p=m.paused;vids.forEach(v=>{v.currentTime=m.currentTime;p?v.play().catch(()=>{}):v.pause()})};
ctl.querySelector('[data-c=prev]').onclick=()=>{const t=Math.max(0,m.currentTime-1/fps);vids.forEach(v=>{v.pause();v.currentTime=t})};
ctl.querySelector('[data-c=next]').onclick=()=>{const t=m.currentTime+1/fps;vids.forEach(v=>{v.pause();v.currentTime=t})};
ctl.querySelector('[data-c=start]').onclick=()=>{vids.forEach(v=>{v.pause();v.currentTime=0})}}
function lightbox(src){const lb=document.getElementById('lb');lb.querySelector('.c').innerHTML=isVid(src)?`<video src="${src}" controls autoplay muted></video>`:`<img src="${src}">`;lb.classList.add('on')}
document.getElementById('lb').onclick=e=>{if(e.target.classList.contains('x')||e.target.id==='lb'){e.currentTarget.classList.remove('on');e.currentTarget.querySelector('.c').innerHTML=''}};
document.addEventListener('keydown',e=>{if(e.key==='Escape')document.getElementById('lb').click()});
const cmp=document.getElementById('cmp');if(cmp){cmp.querySelector('[data-blind]').onclick=()=>{st.blind=st.blind?0:1;renderCompare();save()};
cmp.querySelectorAll('[data-z]').forEach(b=>b.onclick=()=>{st.zoom=Math.max(.25,Math.min(8,+(st.zoom*(+b.dataset.z)).toFixed(3)));renderCompare();save()});
cmp.querySelector('[data-export]').onclick=exportVotes}
document.querySelector('[data-theme-toggle]').onclick=()=>{const r=document.documentElement;const dark=r.dataset.theme?r.dataset.theme==='dark':window.matchMedia('(prefers-color-scheme: dark)').matches;r.dataset.theme=dark?'light':'dark'};
window.addEventListener('hashchange',()=>{st=readState();tabs();renderCompare()});
tabs();renderCompare();
"""


def checked_report_data(rdir: pathlib.Path) -> dict:
    data = read_report_data(rdir)
    config = rdir / "report.json"
    if not isinstance(data, dict) or not isinstance(data.get("samples", []), list):
        raise SystemExit(f"{config}: expected a report object with an optional samples array")
    # Selection, share links and blind votes all address samples by their exact ID.
    seen = {}
    for index, sample in enumerate(data.get("samples", [])):
        sid = sample.get("id") if isinstance(sample, dict) else None
        if not isinstance(sid, str) or not sid.strip():
            raise SystemExit(f"{config}: samples[{index}].id must be a nonblank string")
        if sid in seen:
            raise SystemExit(f"{config}: samples[{index}].id duplicates samples[{seen[sid]}].id: {sid!r}")
        seen[sid] = index
    return data


def read_report_data(rdir: pathlib.Path) -> dict:
    config = rdir / "report.json"
    if not config.exists():
        return {"samples": []}

    def unique_object(pairs):
        # A renderer must not silently select the last of two report values.
        # Detect duplicates even in nested sample, variant and ranking objects.
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise SystemExit(f"{config}: duplicate JSON key {key!r}")
            obj[key] = value
        return obj

    def finite_float(token):
        # The viewer reads this payload with JSON.parse. Python's decoder also
        # accepts NaN/Infinity, and a large exponent can overflow to infinity.
        value = float(token)
        if not math.isfinite(value):
            raise SystemExit(f"{config}: report numbers must be finite (got {token})")
        return value

    return json.loads(config.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object,
                      parse_float=finite_float, parse_constant=finite_float)


def build(rdir: pathlib.Path, title: str | None, copy: bool, *, data: dict | None = None) -> pathlib.Path:
    tabs, bodies = [], []
    for tid, name, rel in MD_FILES:
        p = rdir / rel
        if not p.exists():
            continue
        markdown = p.read_text(encoding="utf-8-sig")
        if markdown.strip():
            tabs.append((tid, name))
            link_dir = rel.rpartition("/")[0]
            bodies.append(f'<section class="tab" id="{tid}">{md_to_html(markdown, link_dir)}</section>')
    if data is None:
        data = checked_report_data(rdir)
    if copy:
        copy_media(rdir, data)
    prepare_media_urls(rdir, data)
    if data.get("samples"):
        tabs.insert(0, ("cmp", "对比"))
        helps = "".join(f"<dt>{html.escape(k)}</dt><dd>{html.escape(v)}</dd>" for k, v in data.get("metrics_help", {}).items())
        bodies.insert(0, f"""<section class="tab" id="cmp">
<div class="bar tags"></div>
<div class="bar"><button class="ctl" data-mode="split">两路分割</button><button class="ctl" data-mode="grid">N 路并排</button>
<button class="ctl" data-z="0.5">缩小</button><button class="ctl" data-z="2">放大</button>
<button class="ctl" data-blind>盲评</button><button class="ctl" data-export>导出盲评</button>
<span id="vctl" class="bar" style="display:none;margin:0"><button class="ctl" data-c="start">⏮</button><button class="ctl" data-c="prev">◀ 帧</button><button class="ctl" data-c="play">▶ / ❚❚</button><button class="ctl" data-c="next">帧 ▶</button><span class="help t"></span></span></div>
<div class="layout"><div class="list"></div><div class="view"></div></div>
{f'<h3>指标说明</h3><dl class="help">{helps}</dl>' if helps else ''}
</section>""")
    if not tabs:
        raise SystemExit("nothing to render: need 00-README.md or report.json")
    ttl = title or data.get("title") or f"peerscope · {rdir.name}"
    nav = "".join(f'<button data-t="{tid}">{html.escape(n)}</button>' for tid, n in tabs)
    data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    page = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(ttl)}</title><style>{CSS}</style></head><body>
<header><h1>{html.escape(ttl)}</h1><nav>{nav}</nav><button class="ctl" data-theme-toggle style="margin-left:auto">明/暗</button></header>
<main>{''.join(bodies)}</main>
<div class="lb" id="lb"><span class="x">×</span><div class="c"></div></div>
<script type="application/json" id="data">{data_json}</script>
<script>{JS}</script></body></html>"""
    out = rdir / "report.html"
    out.write_text(page, encoding="utf-8")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("round_dir")
    ap.add_argument("--copy-media", action="store_true")
    ap.add_argument("--title")
    a = ap.parse_args()
    rdir = pathlib.Path(a.round_dir).expanduser().resolve()
    data = checked_report_data(rdir)
    # Record original source paths before the renderer rewrites copied media.
    missing = [i.get("src") for s in data.get("samples", []) for i in [s.get("input")] + s.get("variants", [])
               if i and i.get("src") and not re.match(r"^https?://", i["src"]) and not (rdir / i["src"]).is_file()]
    out = build(rdir, a.title, a.copy_media, data=data)
    print(json.dumps({"report": str(out), "samples": len(data.get("samples", [])), "missing_media": missing}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
