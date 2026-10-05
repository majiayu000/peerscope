#!/usr/bin/env python3
"""Mechanical delivery gate for a peerscope round.

Usage: check_round.py <workspace_root>/rounds/<YYYYMMDD-sN>/ [--plan]

--plan: the user asked for a plan/protocol first. Only 00-README.md is required,
an unconfirmed premise is a warning (the open questions must be listed in
00-README.md), and nothing claimed may be a verdict yet.

Catches mechanical omissions only (missing files, untagged claims, unsupported
"lead" claims, perf claims without raw data, incomplete ledger rows, missing
coverage). Judgment quality still needs human/agent review.
Exit code 1 when any ERROR is found.
"""
import csv
import json
import pathlib
import re
import sys

EV = re.compile(r"\[E([0-5])\]")
DV = re.compile(r"\[D([0-4])\]")
POPULAR = re.compile(r"更受欢迎|用户更喜欢|用户更偏好|更值|口碑更好|满意度更高")
PARITY = {"must-match", "differentiate", "skip-proposed"}
WIN = re.compile(r"优势|领先|更好|更快|胜出|超过|碾压|最强|第一名")
VERDICT = re.compile(r"优势|领先|持平|缺口|更好|更快|落后|胜出")
PERF = re.compile(r"p50|p95|p99|吞吐|延迟|latency|throughput|RSS|token/s|req/s|冷启动|首字节|\d+\s*ms\b", re.I)
NEGATED = re.compile(r"不能说|不可验证|无法证明|没有证据|不说|未证实|不能声称")
TEMPLATE_LINE = re.compile(r"^\s*(<!--|\|\s*-{3})")
# lines that define how a verdict will be made, not verdicts themselves
# A line counts as a method definition only if it is *labelled* as one (starts with
# 判定规则/判定标准/判定词/规则/方法) or is a bare list of verdict words; and even then
# it may not contain an actual comparative claim. Keyword anywhere is not enough.
METHOD = re.compile(r"^\s*(?:[-*>]\s*)?(?:\*\*)?(?:判定规则|判定标准|判定词|判定方法|规则|方法)(?:\*\*)?\s*[:：]"
                    r"|(优势|持平|缺口|落后|完整|部分)\s*`?\s*/\s*`?\s*(优势|持平|缺口|不可验证|落后|部分|缺失)")
CLAIM = re.compile(r"(我们|我方|本产品).{0,30}(比|超过|领先|胜出|更快|更好|更强)|比.{0,20}(竞品|他们|对手).{0,10}(更|快|好|强)|\d+(\.\d+)?\s*(倍|x|×)")


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--plan"]
    plan = "--plan" in sys.argv[1:]
    if len(args) != 1:
        print(__doc__)
        return 2
    rdir = pathlib.Path(args[0]).expanduser().resolve()
    if not rdir.is_dir():
        print(f"ERROR round dir not found: {rdir}")
        return 2
    errors, warns = [], []
    m = re.search(r"-s([0-3G])$", rdir.name)
    stage = None if not m else (m.group(1) if m.group(1) == "G" else int(m.group(1)))
    if stage is None:
        errors.append(f"round dir name must end with -s<0-3|G>: {rdir.name}")
    growth = stage == "G"
    numeric = stage if isinstance(stage, int) else None

    state_path = rdir.parent.parent / "state.json"
    state = {}
    if not state_path.exists():
        errors.append(f"missing {state_path}")
    else:
        state = json.loads(state_path.read_text())
        prem = state.get("premise", {})
        readme_p = rdir / "00-README.md"
        readme_txt = readme_p.read_text() if readme_p.exists() else ""
        by = prem.get("confirmed_by", "")
        if prem.get("confirmed") and by == "user":
            pass  # user-confirmed
        elif by == "assumed":
            # honest path: proceeding on disclosed assumptions (confirmed may be true or false)
            warns.append("premise is assumed, not user-confirmed — conclusions are conditional")
            if "假设" not in readme_txt:
                errors.append("premise was assumed: 00-README.md must state the conclusions rest on 假设")
        elif prem.get("confirmed"):
            errors.append("premise.confirmed=true but confirmed_by is not 'user' — use confirmed_by='assumed' and disclose, or get user confirmation")
        elif plan:
            warns.append("premise not confirmed yet (plan round) — open questions must be in 00-README.md")
        else:
            errors.append("state.json premise not confirmed — 前提卡未经用户确认（若按假设推进，写 confirmed_by='assumed' 并在 README 披露）")

    tier = state.get("tiers", {}).get(rdir.name, "standard")
    required = ["00-README.md", "01-competitor-research.md", "02-my-plan.md"]
    if numeric and numeric >= 1 and (tier == "deep" or (rdir / "03-catchup-ledger.md").exists()):
        required.append("03-catchup-ledger.md")  # standard tier writes 03 only when the user asked for it
    if growth:
        required = ["00-README.md", "04-growth.md"]
    if tier == "quick" or plan:
        required = ["00-README.md"]
    texts = {}
    for name in required:
        p = rdir / name
        if not p.exists() or len(p.read_text().strip().splitlines()) < 3:
            errors.append(f"{name} missing or empty")
        else:
            texts[name] = p.read_text()

    readme = texts.get("00-README.md", "")
    if readme and not re.search(r"覆盖率|候选[:：]", readme):
        errors.append("00-README.md lacks a coverage statement (覆盖率)")
    if readme and not re.search(r"没做到|未完成|未做", readme):
        errors.append("00-README.md lacks a 没做到/未完成 section")
    if plan and readme and not re.search(r"待确认|需要你|问题|Q1", readme):
        errors.append("plan round: 00-README.md must list the questions awaiting the user")

    if tier == "quick":
        for i, line in enumerate(readme.splitlines(), 1):
            if WIN.search(line) and not NEGATED.search(line):
                errors.append(f"00-README.md:{i} quick tier may not claim 优势/领先 (no eval run): {line.strip()[:80]}")
        if readme and "未实测" not in readme:
            errors.append("quick tier README must state 未实测")
    if tier == "deep" and not growth and not plan and not (rdir / "report.html").exists():
        warns.append("deep tier without report.html (scripts/build_report.py)")

    perf_raw = list((rdir / "eval" / "perf" / "raw").rglob("*.json")) if (rdir / "eval" / "perf" / "raw").exists() else []
    for name in ("00-README.md", "01-competitor-research.md", "02-my-plan.md", "04-growth.md"):
        for i, line in enumerate(texts.get(name, "").splitlines(), 1):
            if TEMPLATE_LINE.match(line):
                continue
            loc = f"{name}:{i}"
            dlevels = [int(x) for x in DV.findall(line)]
            if POPULAR.search(line) and not NEGATED.search(line) and (not dlevels or max(dlevels) < 2):
                errors.append(f"{loc} demand-side claim needs [D2]+: {line.strip()[:80]}")
            if not VERDICT.search(line) or (METHOD.search(line) and not CLAIM.search(line)):
                continue
            levels = [int(x) for x in EV.findall(line)]
            if not levels and dlevels:
                continue
            if not levels:
                errors.append(f"{loc} verdict without evidence level: {line.strip()[:80]}")
                continue
            if WIN.search(line) and not NEGATED.search(line) and max(levels) < 4:
                errors.append(f"{loc} win/lead claim needs E4+ (has E{max(levels)}): {line.strip()[:80]}")
            if PERF.search(line) and WIN.search(line) and not NEGATED.search(line):
                if 5 not in levels:
                    errors.append(f"{loc} performance claim needs [E5]: {line.strip()[:80]}")
                elif not perf_raw:
                    errors.append(f"{loc} [E5] performance claim but eval/perf/raw/ has no data")

    proto_p = rdir / "eval" / "perf" / "PROTOCOL.md"
    if proto_p.exists():
        pt = proto_p.read_text()
        for need, label in ((r"胜出标准|改善门槛", "胜出标准/改善门槛"), (r"不能退步", "不能退步的指标"), (r"区间|误差", "误差处理")):
            if not re.search(need, pt):
                errors.append(f"eval/perf/PROTOCOL.md lacks {label}")
    if tier != "quick":
        if plan:
            pool = readme + "".join(pp.read_text() for pp in (rdir / "eval").rglob("PROTOCOL.md")) if (rdir / "eval").exists() else readme
            if "关键事实核验" not in pool:
                errors.append("plan round lacks a 关键事实核验 table (in 00-README or a PROTOCOL): versions/names/configs the plan depends on")
        elif "01-competitor-research.md" in texts and "关键事实核验" not in texts["01-competitor-research.md"]:
            errors.append("01-competitor-research.md lacks a 关键事实核验 table (facts that would change the conclusion, re-checked)")
    if perf_raw:
        proto = rdir / "eval" / "perf" / "PROTOCOL.md"
        if not proto.exists():
            errors.append("eval/perf/raw exists but eval/perf/PROTOCOL.md is missing")
        elif "用户已确认" not in proto.read_text():
            warns.append("eval/perf/PROTOCOL.md not marked 用户已确认")

    metrics = rdir / "eval" / "quality" / "all_metrics.csv"
    if metrics.exists():
        with metrics.open() as f:
            n = sum(1 for _ in csv.reader(f)) - 1
        body = texts.get("01-competitor-research.md", "") + readme
        if n < 10 and "pilot" not in body.lower():
            errors.append(f"quality eval has only {n} samples but report does not call it a pilot")
        if not (rdir / "eval" / "quality" / "PROTOCOL.md").exists():
            errors.append("eval/quality has metrics but no PROTOCOL.md")

    ledger = texts.get("03-catchup-ledger.md", "")
    rows = [l for l in ledger.splitlines() if re.match(r"^\|\s*G\d+", l)]
    if numeric and numeric >= 1 and not rows and not plan and "03-catchup-ledger.md" in texts:
        warns.append("03-catchup-ledger.md has no G## rows")
    for l in rows:
        cells = [c.strip() for c in l.strip().strip("|").split("|")]
        if len(cells) < 11:
            errors.append(f"ledger row has {len(cells)} cols (<11, template has parity+kano): {l[:60]}")
            continue
        for idx, label in ((1, "能力"), (2, "我方现状"), (3, "竞品依据"), (4, "要做的工作"), (5, "验收标准")):
            if not cells[idx]:
                errors.append(f"ledger {cells[0]} empty {label}")
        if cells[7] not in PARITY:
            errors.append(f"ledger {cells[0]} parity must be one of {sorted(PARITY)} (got {cells[7]!r})")

    peers = state.get("peers", [])
    if numeric is not None and numeric <= 2 and len(peers) < 10:
        warns.append(f"state.json lists {len(peers)} peers (<10 candidates); explain in coverage if intentional")

    for w in warns:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    print(f"\n{len(errors)} error(s), {len(warns)} warning(s)")
    (rdir / "checks").mkdir(exist_ok=True)
    (rdir / "checks" / "deliver.txt").write_text(
        "\n".join([f"ERROR {e}" for e in errors] + [f"WARN {w}" for w in warns]) + "\n")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
