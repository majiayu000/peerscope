# 样本库

这些样本都来自用户过去认可的真实报告，做过删节和脱敏。写报告前，先挑一份和本轮同类的样本，照着它的**结构、颗粒度和措辞克制程度**来写。只照抄样本里标了“照抄”的部分；具体产品名、数字和参数都要换成本轮自己的。

| 本轮要做的事 | 先读 |
|---|---|
| 阶段 0：有没有空间、值不值得做 | [stage0-market-and-decision.md](stage0-market-and-decision.md) |
| 阶段 0→1：广泛扫描竞品，再深挖并读源码 | [stage1-competitor-research.md](stage1-competitor-research.md) |
| 某个关键设计“别人怎么做”（登录、凭据、数据模型等） | [key-design-comparison.md](key-design-comparison.md) |
| 阶段 2：功能 + 性能全面对比，以及追赶台账 | [stage2-comparison-and-ledger.md](stage2-comparison-and-ledger.md) |
| 同机性能基准 | [perf-protocol.md](perf-protocol.md) |
| 质量测评体系（场景 × 维度、盲评、排名） | [quality-eval-protocol.md](quality-eval-protocol.md) |
| 对比页 report.html 的验收清单 | [quality-compare-page.md](quality-compare-page.md) |
| 跑题库、算分、给置信区间（模型、Agent） | [llm-bench-reliability.md](llm-bench-reliability.md) |
| 多站点、多页面的真机走查 | [ux-audit-coverage.md](ux-audit-coverage.md) |
| 增长视角：“我为什么没火” | [growth-self-diagnosis.md](growth-self-diagnosis.md) |

这些样本共同体现的写法：

1. **结论先行，措辞克制**。例如“有主要功能链路，但不能称为全项验收完成，也没有证据证明性能领先”。
2. **开头先放证据边界表**，写清本轮做了什么、没做什么。
3. **事实快照和判断分开写**，数字都带口径和日期。
4. **诚实记录作废的数据**，比如整批数据因 fixture 问题作废，要写出原因。
5. **范围锁到具体模块**，并写明“不在范围”的部分。
