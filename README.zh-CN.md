# peerscope

[English](README.md)

同类精品 / 竞品分析 skill，Claude Code 与 Codex 共用一份。

- **按阶段加深**：0 想法期市场调研 → 1 构建期源码级对标 → 2 上线后全维度对比 → 3 同一把尺子持续复评；增长视角 G 可叠加（为什么没火 / 他们怎么火的）
- **广度**：A–F 六组维度（产品本体、体验、问题反馈、项目商业、分发增长、需求与市场侧）；8 类产品形态适配；17 个用户声音信源；20 种采用度数据源；找竞品 SOP（≥10 候选）；替代物（现状/不作为）也算对手
- **深度**：八类对照 eval —— 体验（复用 `eval` skill）、性能、质量、成本、稳健性、安全自评、兼容性、Agent 可用性
- **方法库**：Kano、JTBD、ODI、定位 2x2、win/loss、按场景加权、转换成本、定价归一化、parity 分类
- **两条证据轴**：E0–E5（产品）、D0–D4（需求侧）；没有 E4+ 不说领先，没有 D2+ 不说更受欢迎
- **独立审查**：每轮交付前派一个不参与调研和判断的第三方审查 agent，抽查事实、核对措辞与证据；关键词脚本只做提示，不做判定

## 结构

```
skills/peerscope/
  SKILL.md                 编排流程（入口）
  references/              按阶段 / eval 类型按需加载
  examples/                用户过去认可的真实报告节选（已脱敏），按场景索引
  assets/                  竞品卡、追赶台账、报告、性能协议模板
  scripts/
    init_workspace.py      创建/续用工作区与轮次
    scan_claims.py         列出强结论句子，给独立审查参考（不判定）
    bench_summary.py       性能原始数据 → p50/p95/p99 表
    issue_stats.py         GitHub issue 健康度（需要 gh）
    build_report.py        单页对比报告（筛选/分割线/同步播放/盲评/URL 状态）
    adoption_stats.py      采用度/健康度（npm/PyPI/crates/Docker/brew/HF/插件商店/App Store/Tranco/HN/gh/Scorecard…），--snapshot 算增速
evals/                     skill 自身的测试用例与结果
tests/                     脚本单测
```

## 安装

先初始化 Claude Code 或 Codex，再选一个准备长期保留源码的位置。首次安装：

```bash
git clone https://github.com/majiayu000/peerscope.git &&
  cd peerscope &&
  ./install.sh
```

已有仓库就从仓库根目录运行 `./install.sh`。脚本只在已有的 `~/.claude` 或 `~/.codex` 下安装，按需创建 `skills/` 并链接本仓库的 skill。安装后请保留仓库；如果移动了仓库，从新位置再运行一次 `./install.sh`，更新符号链接。

## Eval（`claude plugin eval`）

仓库本身是一个 plugin（`.claude-plugin/plugin.json`），用例在 `evals/cases/`，由 `evals/build_cases.py` 生成，改用例请改脚本后重新生成。

- `smoke`：检查 eval 环境的网络、git、WebSearch 是否可用，先跑它。
- `accuracy-*`：真实公开仓库（quotabar、biannianshi、harness），打分规则来自 2026-10-07 试用中独立审查找出的错误，衡量**第一稿的事实准确度**（不开审查循环）。产品会变，旧分数要先核对标准答案是否过期。
- `process-*`：原来 skill-creator 格式的 4 个用例，衡量流程是否照做。

需要已登录的 `claude` CLI（在自己的终端里运行）：

```bash
claude plugin eval . --tag smoke --ablation none --no-publish
```

```bash
claude plugin eval . --tag accuracy --ablation with-without --runs 1 --allow-tools Bash WebSearch WebFetch --no-publish
```

## 开发

```bash
python3 -m pytest -q tests
```
