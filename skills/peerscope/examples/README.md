# 样本库

这些样本都来自用户过去认可的真实报告，做过删节和脱敏。写报告前，先挑一份和本轮同类的样本，照着它的**结构、颗粒度和措辞克制程度**来写。只照抄样本里标了“照抄”的部分；具体产品名、数字和参数都要换成本轮自己的。

样本是写法参照，不是本轮的证据。即使样本里的产品和本轮是同一个（例如 Cove），也不要把样本内容当成用户这一轮的事实或决定来引用。只能写“样本库里有一份同产品的旧报告”，然后向用户要原件路径；拿到原件后再按 §0 的“先查本地同题调研”增量更新。因为样本做过删节，而且可能已经过时。2026-10-07 的 gateway eval 里，装 skill 组就把样本里的范围划分当成了“你 10-01 那份报告”的结论来引用。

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
