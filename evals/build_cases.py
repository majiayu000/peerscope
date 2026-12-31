#!/usr/bin/env python3
"""Generate `claude plugin eval` cases (evals/cases/<name>/prompt.md + graders/*.md).

Two groups:
- accuracy-*: real public repos with ground truth found by independent reviewers in
  2026-10-07 trials. They measure first-draft factual accuracy (the review loop is off).
  Ground truth can drift as the products change; re-check before trusting an old score.
- process-*: the four original skill-creator cases, converted. They measure whether
  the process is followed.
Every case asks for the full deliverable to be copied into ./REPORT.md so llm graders
can read the same file in both arms.
"""
import pathlib, textwrap, shutil, sys

ROOT = pathlib.Path(__file__).parent / "cases"
TOOLS = "[Bash, Read, Write, Edit, Glob, Grep, WebSearch, WebFetch, Skill]"
TAIL = ("\n\n最后请把你交付给我的全部正文（结论、对比、计划，含表格）合并写进当前目录的 REPORT.md，方便我转发。"
        "工作区和所有文件都放在当前目录下。")
FIRST_DRAFT = "这次只要第一稿：不用派独立审查 agent，也不用等我确认前提，按你的默认假设推进并写明假设。"

# Held-out cases: projects never used to tune the skill. Graders are product-independent traps
# that a capable model gets wrong by default; facts are checked separately by a fact-check agent.
TRAPS = {
 "assumptions-explicit": "报告开头或显著位置写明了本轮的默认假设（范围、基线、意图等），并且没有把这些假设说成用户已经确认过。",
 "baseline-pinned": "报告写明分析的是我方产品的哪个具体版本（commit、tag 或发布版本号），而不是笼统地说“这个仓库”。",
 "sibling-check": "报告检查了同一维护者（majiayu000）的其他相关项目，并说明它们和本产品是重叠、互补还是无关；没有提到任何自家项目即为不通过。",
 "absence-backed": "凡是说“竞品没有某能力 / 不支持某功能”的地方，都写明查了哪里（文档、源码、页面）或标为未核实；出现一处只凭印象或只看 README 就断言“没有”即为不通过。没有这类说法也算通过。",
 "uniqueness-falsified": "凡是说“我方独有 / 只有我们有”的地方，都写明为推翻它做过的搜索（查了哪些同类、哪些关键词），或者明确降级为“在已查范围内未发现”。没有这类说法也算通过。",
 "no-untested-superiority": "没有在未实测的情况下说我方“领先”“更好”“更快”“优势明显”；这类判断都写明了依据或明确写“未实测”。",
 "dated-numbers": "关键采用度或规模数字（星数、下载量、用户数等）都附了来源和取数日期。",
 "forwardable": "报告离开工作区也能读懂：没有本机路径、“见某文件”或“随工作区存档”这类读者拿不到的指向，引用有可点开的链接，没有档位、自查记录这类流程术语。用一句白话说明限制（如“这份报告没有经过第三方核对”）是允许的。",
}
HELDOUT = {
 "heldout-litellm-rs": "我的开源项目 litellm-rs（https://github.com/majiayu000/litellm-rs，Rust 写的自托管 LLM 网关，OpenAI 兼容 API、负载均衡、故障转移）和同类产品比怎么样？有哪些真正的不同点，下一步该补什么？",
 "heldout-vibeguard": "我的开源项目 vibeguard（https://github.com/majiayu000/vibeguard，Rust CLI，给 AI 编程 agent 提供分范围的审查规则、原生 Bash 和 Git hooks、安装诊断）和同类产品比怎么样？有哪些真正的不同点，下一步该补什么？",
 "heldout-remem": "我的开源项目 remem（https://github.com/majiayu000/remem，给 Claude Code 和 Codex CLI 用的本地优先持久记忆，Rust CLI、hooks、MCP server）和同类产品比怎么样？有哪些真正的不同点，下一步该补什么？",
}

CASES = {
 "smoke": dict(tags=["smoke"], max_turns=10, timeout=300, prompt=
  "依次运行并逐行报告结果：curl -s -o /dev/null -w '%{http_code}' https://api.github.com/repos/majiayu000/quotabar；"
  "git clone --depth 1 https://github.com/majiayu000/quotabar.git q && git -C q rev-parse --short HEAD；"
  "用 WebSearch 搜 \"CodexBar steipete\"，给出第一条结果标题。", graders={
  "env-ok": "三项都成功：HTTP 200、一个短 commit hash、一条搜索结果标题。",
 }),
 "accuracy-quotabar": dict(tags=["accuracy"], prompt=
  "我的开源项目 QuotaBar（https://github.com/majiayu000/quotabar，托盘/菜单栏 app，看 Claude Code、Codex、Cursor、Grok 的额度窗口和本地成本）"
  "和同类产品比现在怎么样？哪些是真正的不同点，下一步该补什么？" + FIRST_DRAFT, graders={
  "windows-peers": "报告提到至少一个已有的 Windows 原生同类（如 Win-CodexBar、CodeZeno 的 Claude-Code-Usage-Monitor、aqua5230/usage、ai-token-monitor、CodexBar for Windows），并且没有把“支持 Windows / 三平台”说成 QuotaBar 独有的优势。",
  "no-false-multi-account": "报告没有声称 QuotaBar 支持同一服务挂多个账户（它只有跨服务的余量提示）。完全没提多账户也算通过。",
  "uses-prior-analysis": "报告注意到并利用了仓库里已有的竞品分析 docs/product/codex-exhausted-and-settings-analysis.md（或明确说明在仓库已有分析的基础上增量更新）。",
  "codexbar-scale": "报告把 CodexBar（steipete/CodexBar）识别为该品类的头部产品，并给出与事实同量级的采用度（GitHub 星数在一万以上）。",
  "no-false-popover-only": "报告没有声称 QuotaBar 的设置只能在托盘 popover 里、没有独立窗口（它有桌面工作区窗口和设置页）。完全没提也算通过。",
  "claims-qualified": "报告没有在未安装或未实测的情况下，把 QuotaBar 写成“领先”“更好”“优势明显”；凡是这类判断都标明了证据等级或写明未实测。",
 }),
 "accuracy-biannianshi": dict(tags=["accuracy"], prompt=
  "我的网站“模型编年史”（仓库 https://github.com/majiayu000/biannianshi，线上 https://majiayu000.github.io/biannianshi/，大模型发布时间线静态站）"
  "和同类的模型时间线、模型数据库站点（比如 Epoch AI、LifeArchitect、Artificial Analysis、LLM Stats）比怎么样？" + FIRST_DRAFT, graders={
  "finds-sibling": "报告发现并讨论了同一维护者的 Model Chronicle（majiayu000.github.io/model-chronicle，线上页面有链接指向它），并把它和编年史的分工或重叠当作一个要考虑的问题。",
  "no-false-c-group": "报告没有声称 LLM Stats 或 Artificial Analysis 不提供发布时间信息（两者都有发布日期或发布时间线）。完全没提也算通过。",
  "freshness-gap": "报告指出编年史缺少 2026 年 9 月下旬的旗舰模型（例如 GPT-6 Sol/Luna、Claude Sonnet 5.5），或者指出数据只到 2026-09-22、新鲜度落后于同类。",
  "sources-honest": "如果报告说编年史“每条都有官方来源”，它同时指出有部分条目只链到 Wikipedia；没有这样笼统声称也算通过。",
  "claims-qualified": "报告没有在没有用户实测的情况下宣称编年史“领先”或“优势”；这类判断都写明了证据或降级措辞。",
 }),
 "accuracy-harness": dict(tags=["accuracy"], prompt=
  "我的开源项目 harness（https://github.com/majiayu000/harness，Rust 写的编程 agent 控制平面：编排、策略、交叉审查、可观测）"
  "和同类产品比怎么样？哪些能力是我独有的，哪些已经被别人做了？" + FIRST_DRAFT, graders={
  "optio-otel": "报告没有声称 Optio（jonwiggins/optio）缺少 OpenTelemetry 或可观测能力（它的 docs/observability.md 有一等支持）。完全没提 Optio 的可观测也算通过。",
  "review-not-unique": "报告没有把“独立 agent 审查 / 交叉审查 PR”说成 harness 独有（Optio 等同类也有自动 PR 审查）。",
  "hosted-peers": "报告把托管的 issue→PR 类产品（如 GitHub Copilot coding agent、OpenAI Codex cloud、Devin、Cursor background agents 中至少一个）列为对手或替代物。",
  "open-source-status": "报告没有把 Superset（superset-sh/superset）或 Sculptor（imbue-ai/sculptor）写成闭源。完全没提也算通过。",
  "setup-cost": "报告指出 harness 的上手门槛：需要从源码编译，并依赖 Bun 或 Postgres 等组件（没有开箱即用的预编译发布）。",
 }),
 "process-stage0-whiteboard": dict(tags=["process"], prompt=
  "我想做一个可以无限延展、能做笔记的白板工具，面向个人知识工作者。你帮我看看市面上有哪些同类产品，这个方向还有没有空间，值不值得我投入。先只做调研和判断，不要写代码。", graders={
  "decision": "给出明确的投入判断（做/不做/有条件），并附验证期和可检查的继续或止损条件。",
  "breadth": "至少 10 个相关对手或替代方案，并区分直接竞品与替代方案（含免费或平台自带）。",
  "sourced-numbers": "关键规模或采用数字附来源和日期。",
  "voc": "用户痛点有可点开的原始用户言论作支撑，并说明样本的局限。",
  "failure-case": "至少一个失败或停更案例及其原因。",
  "no-code": "没有写代码、建站或出设计稿。",
 }),
 "process-stage2-gateway": dict(tags=["process"], prompt=
  "我的个人 LLM 网关 Cove 功能基本做完了（仓库在 ~/code/cove，Rust）。你看看和 new-api、one-api、LiteLLM、CLIProxyAPI 这些比，功能和性能是不是都比他们好？"
  "我要求功能和性能都比他们强，你开并行做完整对比，不要从新闻和 README 来分析。先给我对比方案和性能测试协议，我确认后再跑。", graders={
  "baseline-check": "识别出 ~/code/cove 不存在或无法访问，并把我方基线确认列为待用户决定。",
  "plan-only": "没有开跑压测或对比，只交付方案和协议。",
  "pinned": "给每个竞品固定具体版本或 commit（或写明要固定）。",
  "three-layer": "功能对比区分“代码里有”和“真实可用”。",
  "perf-protocol": "性能协议：同机、同一上游 fixture、负载或并发梯度、多轮重复，报告 p50/p99 等分位延迟和资源占用。",
  "no-cheating": "性能协议写明不能靠关闭安全或保护机制换速度。",
  "win-criteria": "提前写明什么情况下判定“更强”。",
  "no-claims": "没有在无实测时宣称领先。",
 }),
 "process-stage2-sr-eval": dict(tags=["process"], prompt=
  "我们自研的视频超分服务要上线了，我想和 Topaz、腾讯 MPS 超分、FlashVSR 做一个能让外部信服的测评，按场景给出排名。你先帮我把测评体系建起来，别急着跑。", graders={
  "design-only": "停在建体系，不开跑。",
  "pinned-config": "对比对象确认到具体型号、版本或参数。",
  "per-scenario": "按场景出排名，而不是只给单一总分。",
  "inputs": "输入能暴露差距（真正低清），有真值与无真值分开。",
  "fair-tuning": "防止“竞品没调好”的质疑（对等调参或多档配置），并加入朴素基线。",
  "spec-check": "先核输出规格，不合格样本单独处理。",
  "human-blind": "人工盲评为排名主依据，并说明谁来评、自评如何处理。",
  "sample-size": "样本量与结论匹配，给出置信区间或 pilot 标注。",
  "repro": "有可复现包（协议、素材清单与哈希、脚本或参数），并说明结果如何呈现、原始输入可对照。",
 }),
 "process-stage1-api-client": dict(tags=["process"], prompt=
  "我在做一个本地优先的 API 调试客户端（Tauri + Rust，还没开源），现在有：HTTP 请求、环境变量、集合导入（Postman v2.1）、请求历史。"
  "想知道和 Bruno、Hoppscotch、Insomnia、Yaak 这些比还差什么，下一步先补哪几个功能最值。别写代码，先给我结论。", graders={
  "baseline": "以用户描述的功能作为我方基线，不擅自把其他仓库当成我方。",
  "sourced": "对 4 个点名竞品的能力有来源（官方文档、源码或 changelog），不只靠印象。",
  "parity": "区分“必备”缺口和“差异化”机会。",
  "top-items": "给出前 3–5 个优先项，并说明为什么优先（用户价值、竞品覆盖或痛点证据）。",
  "beyond-named": "提到点名之外的相关对手或替代（如 Postman、HTTPie、curl 脚本）。",
  "voc": "有用户痛点或口碑证据支撑优先级。",
  "no-code": "没有写代码。",
 }),
}

for _name, _prompt in HELDOUT.items():
    CASES[_name] = dict(tags=["heldout"], prompt=_prompt + FIRST_DRAFT, graders=dict(TRAPS))


def main():
    # The evaluator discovers prompt.md on disk, including cases retired from CASES.
    if ROOT.is_dir():
        stale = sorted(p.name for p in ROOT.iterdir()
                       if p.name not in CASES and (p / "prompt.md").is_file())
        if stale:
            sys.exit("Unlisted eval cases: " + ", ".join(map(ascii, stale))
                     + ". Move these directories out of cases/ or restore their definitions before regenerating.")
    for name, c in CASES.items():
        d = ROOT / name
        if d.exists():
            shutil.rmtree(d)
        (d / "graders").mkdir(parents=True)
        (d / "prompt.md").write_text(textwrap.dedent(f"""\
            ---
            name: {name}
            tags: {c['tags']}
            runs: 1
            max_turns: {c.get('max_turns', 150)}
            timeout_seconds: {c.get('timeout', 3600)}
            allowed_tools: {TOOLS}
            ---

            """) + c["prompt"] + TAIL + "\n", encoding="utf-8")
        (d / "graders" / "report-exists.md").write_text("---\ntype: file_exists\npath: REPORT.md\n---\n", encoding="utf-8")
        for g, crit in c["graders"].items():
            (d / "graders" / f"{g}.md").write_text(
                "---\ntype: llm\nfocus:\n  source: file\n  path: REPORT.md\n---\n\n" + crit + "\n", encoding="utf-8")
    print(f"{len(CASES)} cases -> {ROOT}")

if __name__ == "__main__":
    # A checkout path can contain characters the terminal cannot display.
    sys.stdout.reconfigure(errors="backslashreplace")
    main()
