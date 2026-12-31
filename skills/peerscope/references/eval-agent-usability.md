# eval Agent 可用性：AI agent 用这个产品，顺不顺、成不成

要回答的问题：**一个 AI agent（而非人）通过产品的 MCP / CLI / API 去完成任务时，发现得了接口吗、看得懂报错吗、重试安全吗、K 次里成几次、每次都成吗？**

这是“开发者体验对照”的 agent 版：使用者是 agent，评分看 agent 的完成率和一致性。思路借鉴 τ-bench 的 pass^k、MCP 类 benchmark 和 Terminal-Bench 的 harness 形态。

## 1. 先写协议（和用户确认）

写到 `rounds/<r>/eval/agent/PROTOCOL.md`：

- **对象与接入面**：每家产品暴露给 agent 的面（MCP server / CLI / HTTP API / SDK），版本固定。
- **驱动 agent**：选一个固定的 agent + 模型 + 版本（例如 Claude Code / Codex CLI 某版），所有产品用**同一个** agent 驱动，避免把模型差异算到产品头上。可用 Terminal-Bench 的 Harbor 这类 harness 把 agent 接到沙箱环境里统一跑 [S22]。
- **任务集**：5–15 个代表性任务，每个有**可程序校验的成功条件**（检查最终状态，不看 agent 自述）。借鉴 τ-bench / MCPMark 的任务设计：覆盖 CRUD、多步、需要读返回再决策的任务，而不只是只读查询 [S1][S23]。
- **K**：每个任务独立重跑 K 次（建议 K≥4，对外发布 K≥8），每次全新上下文。

## 2. 五个维度，各自取证

| 维度 | 测什么 | 怎么测 |
|---|---|---|
| 可发现性 | agent 能否仅凭接口自带的描述弄清有哪些能力、参数、约束 | 只给 agent 接入入口（MCP endpoint / `--help` / OpenAPI），不给额外文档，看它能否自己列出并用对工具；MCP 用 Inspector 核对 `tools/list` 的 schema/description 质量 [S21] |
| 报错质量 | 失败时报错是否可操作（说清原因 + 下一步），agent 能否据此自我修正 | 故意制造错误（缺参、越权、超限），记录 agent 是否在同一会话内靠报错自行恢复 |
| 幂等性 | 重复执行同一操作是否安全（不重复扣费/重复写） | 同一操作连发 N 次或在重试中触发，事后核对副作用次数 |
| 任务成功率 | pass@1 与 **pass^k** | 每任务 K 次：pass@1 = 至少成功的比例的单次期望；pass^k = K 次**全部**成功的概率（在产品里的一致性，是能否托付给 agent 的代理指标）[S1] |
| 效率 | 完成任务的工具调用轮数、token、墙钟、是否陷入循环 | harness 记录每次 trace 的轮数与 token |

## 3. 记录与判定

逐次 `eval/agent/raw/<product>/<task>-k<i>.json`：`{product, surface, task, k_index, success:bool, turns, tokens, wall_ms, recovered_from_error:bool, idempotency_violation:bool, trace:"path"}`。

汇总脚本按 (产品 × 任务) 输出 pass@1、pass^k、平均轮数、幂等违规数。

- 主结论是 **pass^k**：pass@1 高但 pass^k 低说明“偶尔能成、不可靠”，不能托付给 agent（τ-bench、MCPMark 都观察到两者差距很大，例如 MCPMark 上最强模型 52.56% pass@1 但仅 33.86% pass^4）[S1][S23]。
- 判定：协议先定实际差异阈值 δ、比较单位和区间算法。同一任务用同一批独立配对重复组（每组每方各跑 K 次）估计 Δ = 我方 pass^k − 竞品 pass^k，直接报告 Δ 的置信区间 [L, U]。L > δ 记 `优势`，U < −δ 记 `缺口`，区间完全落在 [−δ, δ] 内才记 `持平`；其余或重复组不足时记 `不可验证`。不能用两方各自区间的重叠代替配对比较，也不能把同组的 K 次当成 K 个独立的 pass^k 观测。
- 证据等级 E4（有 trace 和可校验的最终状态）；样本量不足（K 小、任务少）只能叫 pilot，写清。
- 可发现性/报错质量这类定性维度，附 agent 的真实 trace 片段作证，AI 的主观评价标“AI 暂评”，以用户判断为准（沿用 SKILL.md 纪律）。

## 4. 做不到时

- 产品没有 agent 可用的接入面（只有人用的 GUI）：这本身是结论——“Agent 不可用 / 需人工”，不是“不可比”。
- 无法程序校验成功：任务重设计到可校验为止，不接受 agent 自述成功。

> [S#] 来源见 [sources.md](sources.md)。
