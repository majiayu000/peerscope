# 并行 lane：拆分、brief、汇总

## 怎么派

| 运行时 | 方式 |
|---|---|
| Claude Code | 在**同一条消息**里发出多个 Agent 调用（general-purpose；只读的 lane 可以用 Explore） |
| Codex | 用 `threads` skill 的 research_spec lane；lane-map 写清写入范围和停止条件 |
| 两边都可选 | 仅在用户同意使用指定外部服务后，用 `multi-ai-research` 向该服务提交下述简报（按 E1 处理） |

lane 之间不共享结论草稿，各自独立取证；主线程负责交叉复核。

要用外部信源的 lane（VoC、growth、market），开工前先探活：跑 `opencli doctor`，并对要用的端点各 curl 一次。失败的信源写进覆盖表，标“失败 + 原因”。只允许调用只读子命令。

## brief 模板（每条 lane 都要写全）

```
你是 peerscope lane <id>：<一句话任务>。只读，除 <evidence 路径> 外不写文件。
背景：<产品一句话>；阶段 <n>；对比范围 <…>；不在范围 <…>。
对象：<竞品名 + 官网/仓库 + 要固定的版本或 commit>
要回答的问题：
  1. …
维度：<从 dimensions.md 挑出的项>
取证要求：
  - 每条事实带 URL 和访问日期；源码引用写 repo@commit:path:line。
  - 发给外部模型前，单独写一份仅含公开事实、公开链接和待质询问题的简报。不要沿用内部 lane 的上下文、整份草稿或附件；需要非公开材料时，先让用户确认具体服务、用途和确切摘录，只发送批准的部分。未经确认就留在内部审查。对外请求不带用户的邮箱、用户名或账号（包括 User-Agent）；需要 UA 时用 `peerscope-adoption/0.1`。
  - 标证据等级 E0–E5（见 evidence.md），搜不到就写“搜不到”，并区分“未公开”和“不存在”。
  - 至少做一次反向检索（缺点、不支持、alternative to）。
产出：
  - 竞品卡，按 assets/competitor-card.md 的格式，写到 <evidence>/<lane-id>/card.md
  - 原始材料（页面快照、截图、clone 路径、命令输出）放在 <evidence>/<lane-id>/
  - 返回给主线程的内容不超过 600 字：结论、最强的 3 个证据、未完成项
停止条件：<例如 深挖完 N 个功能 / 超过 X 分钟就交回已有结果>
```

## 默认 lane 切法

standard 档在任何阶段都不开 lane，由主线程完成；出现明确的信息缺口时，最多针对缺口开 1 条。下面的切法只适用于 deep 档。

**阶段 0（deep 档 3 条）**

- `market`：品类分层地图，≥10 个玩家（商业 + 开源 + 托管），每个玩家的定价和活跃度，失败反例。
- `deep`：5–6 个头部产品深拆，包括功能、定价实价、技术形态、商业模式。
- `pain`：真实用户痛点。来源是 issue（用 `gh` 复核原文）、Reddit、HN、V2EX、X（用 Grok）、应用商店差评，结果做聚类，每类附代表性原话和链接。
- 可选 `self`：用户已有资产的量化，例如 star、流量、来源、已有用户。
- 候选发现按 adoption-sources.md 的 SOP 做，可以由 market lane 负责，也可以单独开一条 `discover` lane。

**阶段 1–2（deep 档）**

- 每个深挖竞品一条 lane：`peer-<name>`。clone 后固定 commit 读源码；闭源产品就去拿静态包或 JS bundle。
- `self`：我方产品按同一份维度清单自查，功能按三层判定，必须引用代码行号，并真实跑过。
- 每类 eval 一条 lane：`eval-exp`、`eval-perf`、`eval-quality`。性能 lane 由协调者**串行**执行，避免并发测量互相干扰。
- `market`：采用度、评价站、VoC、存续、合规（stage-2）。
- `growth-<name>` / `growth-self`：叠加增长视角时开（stage-g-growth）。
- 可选 `second-opinion`：按上述外发边界，把简报交给用户同意的 Grok 或 Gemini 做反向质询。未同意外发就跳过该 lane，不影响内部审查。单独列出哪些意见采纳、哪些不采纳，并说明理由。

**阶段 3**

- `diff-<name>`：拉取每个竞品自上一轮以来的 changelog 和 release，标出新功能和行为变化。
- `rescore`：用 `state.json` 里保存的评分尺子重新评我方。

## 汇总

1. 把各 lane 的竞品卡合并进 `competitors/<name>.md`。按字段更新，旧值连同日期保留在历史小节里。
2. 横向矩阵按“维度 × 产品”排，每格写判定词加证据等级。
3. 对比 lane 之间的冲突，按 evidence.md 的仲裁规则处理。
4. 把 lane 没做完的事项原样写进 00-README 的“没做到”。
