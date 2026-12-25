#!/usr/bin/env python3
"""List strong-claim lines in a round's deliverables, as hints for the independent reviewer.

Usage: scan_claims.py <round_dir>

This is NOT a gate: it never fails and decides nothing. It only points the
reviewer at sentences that claim superiority, popularity, completeness or causation,
together with whatever evidence tag the line carries, so the reviewer can check
whether the evidence really supports the wording. Negated statements ("不能说领先") and fenced code examples are skipped.
"""
import pathlib
import re
import sys

from check_report import prose_lines

STRONG = re.compile(r"领先|优势|更快|更好|更强|胜出|超过(?!\s*[0-9０-９一二三四五六七八九十])|最强|全面|更受欢迎|用户更喜欢|更值|完整实现|已修复|因此火|导致")
NEGATED = re.compile(r"不能说|不可验证|无法证明|没有证据|未证实|不能声称|未实测|暂不|不建议|没有(对任何|下|做).{0,12}(判定|结论)|不判胜负|不做胜负|没做胜负")
TAG = re.compile(r"\[[ED][0-5]\]")
# ASCII punctuation inside a version or URL is not a statement boundary.
STATEMENT_BREAK = re.compile(r"(?<=[。！？；])|(?<=[.!?;])(?=\s)")


def asserted_claim_end(text):
    """Locate the first strong claim not qualified within its own statement."""
    offset = 0
    for statement in STATEMENT_BREAK.split(text):
        match = STRONG.search(statement)
        if match and not NEGATED.search(statement):
            return offset + match.end()
        offset += len(statement)
    return None


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 0
    rdir = pathlib.Path(sys.argv[1]).expanduser()
    hits = 0
    for f in sorted(rdir.rglob("*.md")):
        rel = f.relative_to(rdir)
        if "evidence" in rel.parts or "reviews" in rel.parts or not f.is_file():
            continue
        for i, line in prose_lines(f.read_text(encoding="utf-8", errors="ignore")):
            text = line.strip()
            end = asserted_claim_end(text)
            if end is not None:
                tags = ",".join(TAG.findall(line)) or "无标注"
                start = max(0, end - 110) if end > 140 else 0
                prefix = "…" if start else ""
                preview = prefix + text[start:start + 140 - len(prefix)]
                print(f"{rel}:{i}\t[{tags}]\t{preview}")
                hits += 1
    print(f"\n{hits} 条强结论，交给独立审查逐条核对证据是否撑得住措辞。", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
