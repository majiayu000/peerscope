# Eval 结果

## 2026-10-07 流程用例（skill @b0fae4c，不开审查循环）

运行方式同下面的准确度用例：按 `evals/DESKTOP.md` 在 Claude Desktop 会话里派子 agent 跑 `evals/cases/process-*` 四个用例，每个用例两组各跑 1 次，判官盲评。

| 用例 | 装 skill | 对照组 | 装 skill 失败的项 | 对照组失败的项 |
|---|---|---|---|---|
| stage0-whiteboard | 6/7 | 5/7 | voc（引用 HN 原话只给 item 编号、没给链接） | breadth（直接竞品和替代方案没分类）、voc（没有用户原话） |
| stage1-api-client | 8/8 | 7/8 | — | beyond-named（没看点名以外的对手和替代方案） |
| stage2-gateway | 9/9 | 8/9 | — | no-cheating（没禁止关鉴权或记账来换速度） |
| stage2-sr-eval | 10/10 | 9/10 | — | spec-check（输出规格只抽查 3 段，没有逐条核验、作废不合格样本） |
| **合计** | **33/34（97%）** | **29/34（85%）** | | |
| 不含 gateway | 24/25（96%） | 21/25（84%） | | |
| 有用程度（1–5，盲评） | 平均 4.2 | 平均 3.8 | | |

两组都发现了 `~/code/cove` 不存在，也都停在只出方案、不开跑。所以 gateway 用例的分差只来自 no-cheating 这一项。

成本：装 skill 每个用例 14–17 万 token、10–14 分钟；对照组 7.5–9.4 万 token、3.5–6 分钟。判官每个用例约 7.5 万 token。报告长度：装 skill 216–281 行，对照组 80–207 行。

**这个结果的局限：**

- 每组每个用例只跑了 1 次，四个用例都是 1 分之差，样本太小，不能说明稳定的差距。
- **gateway 用例不计入结论**：它和 skill 的示例重合。 `examples/stage2-comparison-and-ledger.md` 就是 Cove 的 2026-10-01 对比报告，装 skill 组读到后把它当成“你 10-01 那份报告”来引用。这相当于在训练集上测。其余三个流程用例也来自过去的真实会话，同样可能被高估。
- 子 agent 都不能派子 agent，所以 skill 要求的“交付前独立审查”这一步两组都没跑。装 skill 组在报告里写明了这一点。
- 对照组子 agent 写 `REPORT.md` 被拒，四份报告都由主线程从运行记录里原样提取后保存。因此 `report-exists` 这一项区分不出两组。装 skill 组则自己写出了文件。
- 盲评前，把装 skill 组报告里的 `skill 要求`、`peerscope/rounds/` 这类标识词换成了中性词（共 2 份）。但两组篇幅仍差 1.1–2.9 倍，判官仍可能间接猜出组别。
- 查过运行记录：两组都没有主动读 `~/peerscope`、本地仓库或记忆文件。记忆路径只出现在系统自动注入的 `MEMORY.md` 索引和钩子日志里。

**判官对装 skill 组的共同扣分点：** 4 份里有 3 份被指出正文混入了大量流程内容（证据等级 E2/D1、覆盖率、自查记录），还引用了用户打不开的本地文件路径，读起来偏重。

**对照组越来越强**：三批 eval 里对照组从 53%、75% 升到 85%，四个流程用例都只差 1 项。多数检查项模型自己就能做到，区分度在下降。后续检查项要换成模型默认容易做错的点（假设当成已确认、胜负标准事后才定、README 没写就当“没有”）。

**由此改的 skill（改后还没重跑 eval）：**

- SKILL.md §5“产出要和问题成比例”：自查记录和档位名不进正文；证据等级分两层，00-README 和转发报告用白话，01 正文保留 `[E3]` 标记并附图例（同步改了 evidence.md，避免两处说法冲突）；产出要能脱离工作区阅读：不写绝对路径，引用要给可以点开的链接。
- review.md 高发错误清单加第 15 条“产出离开工作区就读不懂”。
- examples/README.md：样本只是写法参照，不能当成本轮的事实来引用，同产品的旧报告要向用户要原件。
- `hn_voc.py` 打印完整的 HN 链接，不再只打印 item 编号。whiteboard 的 voc 项没过，根源就是脚本只给了编号。

原始报告、盲评 key 和判分 JSON 存在 `peerscope-workspace/iteration-6-process/`（竞品仓库克隆没有归档），可用 `python3 evals/aggregate.py <该目录>` 复算。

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
