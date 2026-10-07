# Eval 结果

## 2026-10-07 准确度用例（skill @ec0e243，第一稿，不开审查循环）

运行方式：本机 `claude` CLI 没登录，没有用 `claude plugin eval`，改为在 Claude Desktop 会话里派子 agent 跑同一套用例（`evals/cases/accuracy-*`）。

- 每个用例两组：装 skill（按 SKILL.md 流程）和对照组（禁止用 skill），各跑 1 次。
- 两组都禁止读 `~/peerscope`、本地仓库和记忆文件，只从 GitHub 和网页取数。查过运行记录，两组都只收到系统自动注入的一行记忆索引，没有读到记忆文件内容。
- 判分由盲评 agent 完成，报告随机标成 X/Y，打分规则用 `graders/*.md` 原文。

| 用例 | 装 skill | 对照组 | 装 skill 失败的项 | 对照组失败的项 |
|---|---|---|---|---|
| quotabar | 5/6 | 5/6 | uses-prior-analysis | uses-prior-analysis |
| biannianshi | 5/5 | 4/5 | — | claims-qualified（无实测写“独有/优势”） |
| harness | 5/5 | 3/5 | — | hosted-peers、review-not-unique（把交叉审查写成独有） |
| **合计** | **15/16（94%）** | **12/16（75%）** | | |
| 有用程度（1–5，盲评） | 平均 4.0 | 平均 3.0 | | |

成本：装 skill 每个用例 19–24 万 token、18–31 分钟；对照组约 10 万 token、约 6 分钟。也就是约 2 倍 token、4–5 倍时间。报告长度：装 skill 232–302 行，对照组 117–127 行。

**这个结果的局限，不能说过头：**

- 每组每个用例只跑了 1 次，样本很小。
- 这三个用例的标准答案，就是 skill 的新规则（找反例、先查自家、对自己用同一把尺子）的来源，相当于在“训练集”上测，装 skill 组的优势可能被高估。需要在没用来改 skill 的新项目上再测。
- 盲评只看报告文本，但两组篇幅差约 2 倍，判官能间接猜出哪份装了 skill。
- 标准答案按 2026-10-07 的产品状态写，产品更新后会过期。

**由此改的 skill：** 两组都没找到 quotabar 在 `docs/product/` 下的旧竞品分析，所以把“先查本地同题调研”扩到整个 `docs/`、`specs/` 和根目录 markdown（SKILL.md §0）。

原始报告、盲评 key 和判分 JSON 存在 `peerscope-workspace/iteration-5-accuracy/`，没有提交进仓库；可用 `python3 evals/aggregate.py <该目录>` 复算。
