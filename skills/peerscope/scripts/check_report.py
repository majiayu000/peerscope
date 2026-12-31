#!/usr/bin/env python3
"""Mechanical pre-delivery checks for a peerscope deliverable. Exit 1 if anything is flagged.

Usage: check_report.py <file.md | round_dir>...

Two checks, both cheap enough that the author runs them before every hand-off
and fixes every hit (rephrase, link, or downgrade) instead of arguing with it:

1. forwardable: the report must still make sense after it leaves the workspace.
   Flags local paths, pointers to files the reader cannot open, bare source refs
   (`foo.rs#L12` with no link), bare HN ids, GitHub source links on a moving
   branch, and skill/process jargon.
2. absence: every "competitors don't have it / only we have it" sentence must say
   where it was checked (a link, the search done, "查过没有", "已查范围内") or be
   marked unverified. "（读过源码）" alone does not say where.

Lines inside fenced code blocks are skipped. Section references inside the same
report ("见第二部分") are fine.
"""
import pathlib
import re
import sys

LOCAL_PATH = re.compile(r"(?<![\w.])(/Users/|/home/|/private/|/tmp/|/var/folders/|~/peerscope)")
DRIVE_PATH = re.compile(r"(?<![A-Za-z0-9_.])[A-Za-z]:[\\/]")
UNREACHABLE = re.compile(
    r"随工作区|本轮工作区|工作区存档|工作区里|可以另行提供|另附|附件|"
    r"(?<![\w/])(evidence|reviews|rounds|eval|competitors)/|"
    r"见\s*`?(?!0[0-4]-)[\w./-]+\.(md|json|csv|txt|html|py)\b|见\s*`?(README|CHANGELOG|SECURITY|docs/)"
)
BARE_SRC = re.compile(
    r"`?\b[\w./-]+\.(rs|py|ts|tsx|js|go|java|kt|swift|c|cc|cpp|h|rb|toml|ya?ml|json|md)(#L\d+|:\d+|\s+L\d+)|"
    r"\b(README|CHANGELOG|SECURITY|CONTRIBUTING|DOCS)\b(\.md)?\s*#?L\d+"
)
BARE_HN = re.compile(r"HN\s*(?:item\s*)?#?\s*(\d{6,})")
HN_ITEM_URL = re.compile(
    r"(?:^|[\s<：㐀-鿿]|\]\(|(?:^|\s)\()"
    r"https?://news\.ycombinator\.com/item\?id=([0-9]+)"
    r"(?=$|[&#\s<>()\[\]，。]|[.!?](?=$|\s))"
    # Consume other URL tokens so a nested URL in their query cannot attest to an item.
    r"|https?://[^\s<>\[\]()，。]+",
    re.IGNORECASE,
)
REPO_PATH = re.compile(r"`(?![~/.$])[\w.-]+/[\w./-]*\.(rs|py|ts|tsx|js|go|md|toml|ya?ml|json|example)`")
README_ONLY = re.compile(r"查过没有[^|]*(只看了官方说明|只看(了)? ?README|README 只|README 里没)")
BARE_CHECKED = re.compile(r"查过没有\s*(（(读过|只看|官方|实际|本机|同机|装上)[^）]*）\s*)?(\||$)")
MOVING_BRANCH = re.compile(r"github\.com/[\w.-]+/[\w.-]+/blob/(main|master|HEAD|develop|dev)/")
JARGON = re.compile(
    r"(quick|standard|deep)\s*档|本轮档位|\blanes?\b|前提卡|confirmed_by|peerscope|scan_claims|check_report|"
    r"自查记录|审查 agent|E[0-5]\s*/\s*D[0-4]|证据轴|"
    r"正文已(写|改|更新|删)|已(按.{0,12})?降级|结论已降级|已从.{0,12}(删除|删掉)|已更正|"
    r"must-match|skip-proposed|\bdifferentiate\b|\bparity\b"
)
EVIDENCE_CODE = re.compile(r"(?<![A-Za-z0-9])[ED][0-5](?![0-9A-Za-z])")
LEGEND = re.compile(r"图例|证据等级[:：]")
MD_LINK = re.compile(r"\[[^\]]*\]\(([^)]*)\)")
# Match local destinations only at the start; public URLs may contain identical path components.
WORKSPACE_LINK_TARGET = re.compile(
    rf"(?i:file:)|{LOCAL_PATH.pattern}|{DRIVE_PATH.pattern}|"
    r"(?:\.\.?/)*(?:evidence|reviews|rounds|eval|competitors)/"
)
INLINE_CODE = re.compile(r"`[^`]*`")
# Mask whole HTTP destinations before MD_LINK can truncate them at an inner ')'.
DRIVE_IGNORED = re.compile(
    rf"{INLINE_CODE.pattern}|"
    r"""(?:\[[^\]]*\]\(|(?<![A-Za-z0-9_]))https?://[^\s<>"'`|，。；：！？、]+|"""
    rf"{MD_LINK.pattern}", re.IGNORECASE,
)

ABSENCE = re.compile(
    r"都没有|均没有|都不支持|均不支持|没有一家|别家没有|别人没有|竞品没有|对手没有|同类(都)?没有|"
    r"头部产品没有|只有我[们方]|我[们方]独有|独有|独家|唯一(一家|一个|的)"
)
ABSENCE_OK = re.compile(
    r"https?://|#L\d|搜(了|过|索)?|查过|查了|已查|在已查范围|未发现|未核实|无法核实|未查|不是独有|不算独有|"
    r"推断|反证|反例|更正|不成立|\d+\s*/\s*\d+|实测|实际走过|帮助里|不再独有|不独有|并非独有|没有(同口径|可比)?数据"
)


def scan_line(line: str, has_legend: bool = True) -> list[str]:
    hits = []
    plain = MD_LINK.sub(lambda m: m.group(0).split("](")[0], line)  # keep link text, drop targets
    unlinked = MD_LINK.sub(" ", line)  # text that is not part of any link
    prose = INLINE_CODE.sub(" ", unlinked)  # also drop `code`, e.g. commands like `cat ~/.ssh/id_rsa`
    if ("/Users/" in line or LOCAL_PATH.search(prose)
            or DRIVE_PATH.search(DRIVE_IGNORED.sub(" ", line))):
        hits.append("forwardable: 本机路径")
    if UNREACHABLE.search(unlinked) or ("](" in line and any(
        WORKSPACE_LINK_TARGET.match(m[1].lstrip(" \t").removeprefix("<"))
        for m in MD_LINK.finditer(INLINE_CODE.sub(" ", line))
    )):
        hits.append("forwardable: 指向读者拿不到的文件")
    if BARE_SRC.search(unlinked):
        hits.append("forwardable: 源码引用没有链接（用 github.com/<o>/<r>/blob/<sha>/<path>#L<n>）")
    if REPO_PATH.search(unlinked):
        hits.append("forwardable: 仓库内路径没有链接（用固定 commit 的 GitHub 链接）")
    linked_hn_ids = set(HN_ITEM_URL.findall(line))
    for m in BARE_HN.finditer(plain):
        if m.group(1) not in linked_hn_ids:
            hits.append("forwardable: HN 编号没有链接（用 https://news.ycombinator.com/item?id=<id>）")
            break
    if MOVING_BRANCH.search(line):
        hits.append("forwardable: GitHub 源码链接没固定到 commit")
    if not has_legend and EVIDENCE_CODE.search(INLINE_CODE.sub(" ", unlinked)):
        hits.append("forwardable: 证据等级代号（E3、D1）没有图例，转发正文改用白话")
    if JARGON.search(plain):
        hits.append("forwardable: 流程术语")
    if BARE_CHECKED.search(line):
        hits.append("absence: “查过没有”没写查了哪里（例如“src/ 和 docs/ 搜 `pre-push` 无结果”）")
    if README_ONLY.search(line):
        hits.append("absence: 只看 README 就判“查过没有”，改成“未查”或去查源码和文档")
    if ABSENCE.search(plain) and not ABSENCE_OK.search(line):
        hits.append("absence: “没有 / 独有”没写查了哪里，也没标未核实")
    return hits


FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)$")
QUOTE_MARKER = re.compile(r" {0,3}>[ \t]?")
LINE_BREAK = re.compile(r"\r\n|[\r\n\v\f\x1c-\x1e\x85\u2028\u2029]")


def split_lines(text: str):
    """Yield str.splitlines() boundaries without building the list."""
    start = 0
    while start < len(text):
        # Slice near 64 Ki characters on a complete line boundary, keeping
        # the fast native splitter and at most one chunk of line objects.
        stop = min(start + 65536, len(text))
        match = LINE_BREAK.search(text, stop)
        end = match.end() if match else len(text)
        yield from text[start:end].splitlines()
        start = end


def prose_lines(text: str):
    """Yield original prose lines, skipping fences within their quote container."""
    fence = None
    fence_depth = 0
    for i, line in enumerate(split_lines(text), 1):
        pos = depth = 0
        while (quote := QUOTE_MARKER.match(line, pos)):
            pos = quote.end()
            depth += 1
        # A fence cannot continue outside its containing block quote.
        if fence is not None and depth < fence_depth:
            fence = None
        # Match at the quote content offset without copying the rest of the line.
        match = FENCE.match(line, pos)
        if fence is not None:
            if (depth == fence_depth and match and match[1].startswith(fence)
                    and not match[2].strip(" \t")):
                fence = None
            continue
        if match and (match[1][0] != "`" or "`" not in match[2]):
            fence = match[1]
            fence_depth = depth
            continue
        yield i, line


def check_file(path: pathlib.Path, root: pathlib.Path) -> int:
    n = 0
    label = path.relative_to(root) if path != root else path.name
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        print(f"{label}: 不是有效的 UTF-8 Markdown；请重新导出为 UTF-8。", file=sys.stderr)
        return 1
    # A legend can appear after codes, so make a cheap first pass. Reuse the
    # same decoded text for diagnostics, without retaining all prose tuples.
    has_legend = bool(LEGEND.search(text)) and any(
        LEGEND.search(line) for _, line in prose_lines(text)
    )
    for i, line in prose_lines(text):
        for h in scan_line(line, has_legend):
            print(f"{label}:{i}\t{h}\t{line.strip()[:120]}")
            n += 1
    return n


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    total = 0
    for arg in sys.argv[1:]:
        p = pathlib.Path(arg).expanduser()
        if p.is_dir():
            for f in sorted(p.rglob("*.md")):
                # The glob also matches directories such as notes.md.
                if f.is_dir():
                    continue
                if not {"evidence", "reviews", "eval"} & set(f.relative_to(p).parts[:-1]):
                    total += check_file(f, p)
        else:
            total += check_file(p, p)
    if total:
        print(f"\n{total} 处需要改，请查看上方诊断。", file=sys.stderr)
        return 1
    print("没有发现问题。", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
