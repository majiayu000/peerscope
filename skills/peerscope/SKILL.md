---
name: peerscope
description: 同类精品 / 竞品分析的分阶段编排：从 0 到 1 的市场调研与投入决策、构建期源码级对标、上线后功能+性能+速度+质量+体验+成本+稳健性+安全+兼容+issue+口碑+增长的全维度对比，到持续复评；内置八类对照 eval（体验、性能、质量、成本、稳健性、安全自评、兼容性、Agent 可用性）和增长归因（产品/分发/时机）。用户说「竞品」「同类精品」「和 XX 对比」「市场调研」「有没有类似的产品」「我的产品比他们好吗」「还差什么」「值不值得做」「做个测评」「追赶清单」「为什么没火」「他们怎么火的」时使用，即使没说“竞品分析”四个字。不用于单纯的代码审查、单个 bug 排查或与竞品无关的自测。
---

# peerscope — 同类精品分析

把「我的产品 vs 同类精品」做成一个**可续跑、按阶段加深、结论有证据等级**的流程。每个阶段都要同时有广度（并行 lane 覆盖足够多的玩家和维度）和深度（读源码、装上用、同机实测、真实用户走查），而不是读新闻和 README 后下结论。

这个 skill 是编排层。它决定开哪些 lane、怎么取证、怎么汇总；具体干活尽量复用已有 skill（见 [references/reuse.md](references/reuse.md)），找不到时按其中的降级方案自己做。

## 0. 先锁前提（不确认不开工）

历史上最贵的返工都来自前提没锁：把参考对象当成底座、拿当前目录的仓库当基线、比错了模块、比错了对象。开工前写出并让用户确认这张卡（用户已在原话里说清的项直接填，不重复问）：

```
产品/想法：<一句话>          阶段：0 想法 / 1 构建 / 2 已上线 / 3 持续
是否从零自研：是/否           我方基线：<仓库路径@commit | 线上地址 | 无>
对比范围：<全产品 | 某模块，如“剪辑时间线”>   不在范围：<…>
意图：借鉴原则 / 高保真对标还原 / 投入决策 / 测评对外发布
已知竞品：<用户给的名单或参考链接>      竞品下限：≥10 个候选，深挖 ≥5 个
可用资源：真机/GPU/账号登录态/预算
```

- 用户给了参考链接、录屏或截图：先拆清它**是什么形态**（例如“这是分类库存监控表，不是返佣站”），复述给用户再继续。
- 竞品只是参照。除非用户明说，不得把竞品当依赖或底座，也不得把当前目录里恰好存在的仓库当成“我方基线”。
- 竞品池不只放同类产品，还要放替代物：现状/不作为、DIY 脚本或表格、相邻工具、平台自带功能（见 methods.md 的 M1）。很多时候真正的对手是“用户什么都不做”。
- 判断产品形态（可以叠加，例如“AI API + CLI”），读 [product-types.md](references/product-types.md)。形态决定哪些维度权重最高、跑哪些 eval、用哪些专属指标。
- 先查本地是否已有同题调研（`docs/peerscope/`、`docs/feature/*/`、`docs/research/`、旧报告）。有就增量更新并沿用原来的评分尺子，不从头再来。

### 选档位（写进前提卡，用户可覆盖）

所有档位都遵守同一套证据规则，区别只在覆盖面和投入。按用户原话选：随口问一句就用 quick；说了“完整 / 全面 / 所有 / 做测评”就用 deep；其他情况用 standard。选好后告诉用户选了哪档，以及每档大概的耗时。

| 档位 | 适用 | lane | 竞品 | eval | 产出 |
|---|---|---|---|---|---|
| **quick** | “有没有类似的”“大概什么水平” | 1–2 条 | ≥10 个候选只列清单，深挖 2–3 个 | 不跑，结论最高 E2/E3，并写明“未实测” | 只写 00-README，含候选表、初步判断、建议是否升档 |
| **standard** | 默认 | 0 条：主线程完成；有明确信息缺口时针对缺口最多开 1 条 | ≥10 个候选，深挖 ≥5 个 | 按产品形态选 1–2 类最关键的 eval，先写协议 | 00–02；用户要求“追赶清单 / 完整 spec / 路线图”时加 03 |
| **deep** | “完整对比”“功能性能都要比他们好”“对外测评” | 每个竞品 1 条，另加 self 和各 eval 各 1 条；阶段 0 是 market / deep / pain 三条 | ≥10 个候选，深挖 ≥5 个，开源的全部固定 commit | 按产品形态把适用的全跑，性能和质量必须实测 | 00–03（04 仅增长轮）+ report.html；详细优先 |

子代理很贵。实测下来，standard 档开 5 条 lane 花了 9.5 倍 token，只多换来约 4 分质量分（满分 30）；不开 lane 时成本约 2 倍。所以 standard 档在任何阶段都默认不开子代理，只在出现明确的信息缺口时，才针对这个缺口开 1 条，例如“用户痛点需要跨 5 个平台抽样”。开了要在 00-README 里写明原因。并行 lane 是 deep 档的能力。

quick 不算完成态。它的结论里不能出现“优势”“领先”，只能写“值得深挖 / 暂不需要”。

### 先看样本

动笔前，先读 [examples/README.md](examples/README.md)，找到和本轮同类的样本。样本和 reference 都是辅助材料，读取被环境权限拦截时不要绕过，在 00-README 的“没做到”里记一笔，然后按 SKILL.md 本身的规则继续。样本来自用户过去认可的真实报告，照着它的结构和颗粒度写，比只照规则写稳得多。

前提卡由用户确认后，写 `premise.confirmed=true, confirmed_by="user"`。用户不在、只能按假设推进时，`confirmed` 保持 false，写 `confirmed_by="assumed"`，并在 00-README 开头写明“本轮结论建立在以下假设上”。不能把自己的假设记成用户已确认。

运行 `python3 scripts/init_workspace.py <工作区> --stage <0-3|G> --name <产品名> --tier <quick|standard|deep>` 创建或续用工作区（见 §5）。

## 1. 判阶段，按阶段加载

只读命中阶段的 reference；阶段升级时之前的证据继续有效。

| 阶段 | 典型说法 | 读 | 核心产出 |
|---|---|---|---|
| 0 想法期 | 有没有类似的、值不值得做、能赚钱吗 | [stage-0-market.md](references/stage-0-market.md) | 市场地图 + 做/不做/有条件做 + 验证期门槛 |
| 1 构建期 | 他们怎么做的、还差什么、完整 spec | [stage-1-build.md](references/stage-1-build.md) | 源码级对标 + 完整 spec 输入 + 追赶台账 |
| 2 已上线 | 比他们好吗、功能性能各方面对比 | [stage-2-compare.md](references/stage-2-compare.md) | 全维度逐项判定 + eval 结果 + 追赶路线 |
| 3 持续 | 现在呢、竞品更新了什么 | [stage-3-monitor.md](references/stage-3-monitor.md) | 同一把尺子复评 + 变化 diff |
| G 增长视角（可叠加） | 为什么没火、他们怎么火的、怎么发布 | [stage-g-growth.md](references/stage-g-growth.md) | 增长曲线 × 事件归因 + 漏斗分层诊断 |

全阶段通用的参考文件：

- [dimensions.md](references/dimensions.md)：A–F 六组维度全集，按阶段裁剪。
- [evidence.md](references/evidence.md)：E/D 两条证据轴，判定分产品层和市场层。
- [lanes.md](references/lanes.md)：并行 lane 的 brief 模板。
- [methods.md](references/methods.md)：M1–M12，包括替代物、Kano、JTBD、ODI、定位、win/loss、按场景加权、转换成本、定价归一化、评价站、访谈问卷工具包、parity 分类。
- [voc-sources.md](references/voc-sources.md)：17 个用户声音信源，以及抽样和聚类方法。
- [adoption-sources.md](references/adoption-sources.md)：采用度和健康度数据源，以及找竞品的 SOP。

## 2. 广度：并行 lane

按 [lanes.md](references/lanes.md) 拆 lane 并**同时**派出（Claude Code 用 Agent 子代理；Codex 用 threads；有 `multi-ai-research` 时用它加 Grok/Gemini 外部视角）。默认切法：

- standard 档：不开（见 §0 档位）。
- deep 档，阶段 0：开市场全景、头部深拆、用户痛点三条。
- deep 档，阶段 1–2：每个深挖竞品一条，我方产品一条，每类 eval 一条。
- 开不出预定数量的 lane 时明说降级，不能悄悄少跑一条。

每条 lane 只读、只回摘要，大输出写进 `evidence/`，主线程只读摘要和关键证据（防止上下文被原始材料淹没）。

## 3. 深度：八类对照 eval（本 skill 的硬能力）

“我们比他们好”只能由 eval 证明，不能由资料推断。按产品形态（product-types.md）和要回答的问题挑选，可以同时跑，每类都是同一条件下的“我方 vs 竞品”对照：

| eval | 回答的问题 | 读 | 证据上限 |
|---|---|---|---|
| **体验对照** | 同一 persona 做同一件事，谁能完成、谁更顺、卡在哪 | [eval-experience.md](references/eval-experience.md)，复用 `eval` skill | E4（代理用户） |
| **性能基准** | 同机同负载下的速度、吞吐、资源占用 | [eval-performance.md](references/eval-performance.md) + `bench_summary.py` | E5 |
| **质量测评** | 产出质量按场景排第几 | [eval-quality.md](references/eval-quality.md) | E5 + 人工判断 |
| **成本** | 同一单位任务各花多少钱，含 TCO 和转售毛利 | [eval-cost.md](references/eval-cost.md) | 单价 E2 + 用量 E5 |
| **稳健性** | 同样的故障下谁能恢复、谁丢数据、谁重复执行 | [eval-robustness.md](references/eval-robustness.md) | E5 |
| **安全自评** | 同一套用例打各家自己的副本，谁泄露、谁被绕过、供应链和遥测情况 | [eval-security.md](references/eval-security.md) | E3–E5 |
| **兼容性** | 真实客户端矩阵，每格 pass/partial/fail | [eval-compat.md](references/eval-compat.md) | E4 |
| **Agent 可用性** | AI agent 通过 MCP/CLI/API 使用时的 pass^k、报错质量、幂等 | [eval-agent-usability.md](references/eval-agent-usability.md) | E4 |

稳健性和安全自评只在**自己有权测试的目标**上做：我方产品、竞品的开源自托管副本、竞品客户端在自己设备上的本地行为。竞品的线上托管服务只做被动观察，不发起压测或攻击。发现竞品漏洞时走负责任披露。

另有贯穿各阶段的**功能核验**：竞品宣称和我方“已实现”都按三层判定（接口存在 → 能跑通 → 真实用户能用完），见 [evidence.md](references/evidence.md)。测试全过、核心包里有命令，都不等于用户能用。

eval 的纪律：

- 先写协议、和用户确认对比对象与具体型号/版本/配置，再跑；用户只要设计时停在设计。
- 先核输出规格（分辨率、帧数、状态码、字段），规格不对的样本 fail-closed 并标出，不进入质量比较。
- 样本量要和结论匹配；5 条只能叫 pilot。
- 不做单一加权总分；分维度报告，每个名次写清依据（哪个指标 / 谁的判断）。
- 质量与体验结论以人工判断为准：内部测评以用户本人为最高权重，对外发布以外部盲评为主榜、用户判断单列；AI 判断标“AI 暂评”。
- 做不到的项标“不可比”并写原因（例如环境不允许监听端口），不能用旧数据或官方数据冒充实测。

## 4. 汇总与判定

1. 用 [evidence.md](references/evidence.md) 的规则仲裁冲突：可复现实测 > 新版本 > 离实现近；多个模型说同一句话不算独立证据。
2. 每个维度、每个功能给判定：`优势 / 持平 / 缺口 / 不可验证`（我方 vs 竞品），或 `完整 / 部分 / 缺失 / 测试假象`（功能核验）。说“领先”至少要 E4，性能结论必须 E5。
3. 结论分两层写：
   - **产品层**：依据 E 轴。
   - **市场层**：分发、采用度、满意度、存续，依据 D 轴。“用户更喜欢、更受欢迎”至少要 D2。
4. （写台账时：阶段 1 起，用户要求或 deep 档；阶段 0 不出台账）默认“竞品做得好的都要学”：所有项都进追赶台账，不以“最小首版”为由擅自删除。每项先做 parity 分类：`must-match / differentiate / skip-proposed`，必要时结合 Kano（见 methods.md 的 M2、M12）。分类决定顺序，不决定去留：P0 先放必备类缺口，`skip-proposed` 交给用户拍板。只有用户限定了范围才裁剪。
5. 用户关心的是某个客群或场景时，按场景加权（methods.md 的 M7），每个场景单独出表，不跨场景合并成一个总分。
6. **关键事实核验**：交付前，把“一旦出错就会改变结论或优先级”的事实逐条重新核一遍，回到一手来源，例如产品名和版本、价格、关键数字、竞品有没有某个能力、默认配置。条数按实际需要，不凑数。结果写进 01 的“关键事实核验”表（计划轮没有 01，就写在 00-README 或协议里，核对计划依赖的版本、产品名和配置）（事实｜影响哪条结论｜来源与日期｜结果：成立 / 更正 / 无法核实）。核验后更正的内容要同步改到正文，无法核实的在结论里降级。
7. 主动写覆盖率：调研了几个产品、深挖几个、跑了几个 eval case、多少样本、哪些信源探活失败、哪些没做到。

## 5. 产物与续跑

工作区默认在被分析项目的 `docs/peerscope/`（想法期还没有仓库时，放在用户指定目录，默认 `~/peerscope/<产品名>/`）：

```
docs/peerscope/
  state.json                 阶段、前提卡、竞品池、评分尺子版本、轮次索引
  competitors/<name>.md      竞品卡（模板 assets/competitor-card.md），跨轮累积
  rounds/<YYYYMMDD>-s<阶段>/
    00-README.md             结论先行 + 本轮做了/没做 + 覆盖率
    01-competitor-research.md  竞品调研（模板 assets/report-research.md）
    02-my-plan.md            我要做的：阶段0 是投入决策，阶段1+ 是 spec 输入 / 改进方案
    03-catchup-ledger.md     追赶台账（模板 assets/catchup-ledger.md，含 parity / kano 列）
    04-growth.md             仅增长视角轮次（-sG）
    eval/                    各类 eval 的协议、原始数据、结果
    report.html              所有对比集中一页（规范见 eval-quality.md §对比页）
    evidence/                pinned-repos.json、截图、录屏帧、外部 AI 原稿、链接快照
```

竞品调研和“我要做的”分成两份文档；聊天里只给结论、覆盖率和路径。

### 产出要和问题成比例

盲评里，篇幅是否合适（R6）是 skill 每次都输的一项：内容重复、空模板、用户没要的台账，都会增加读者负担。规则如下：

- **一件事只写一处，其他地方链接过去**。README 只放结论和链接，不复制 01 或协议里的段落。竞品细节写在 01 里；`competitors/<name>.md` 只在 deep 档，或者这个工作区已经有往期轮次、需要跨轮累积时才写，并且不和 01 重复。
- **用户只要结论时**（例如“先给我结论”“下一步补哪几个”），02 给前 3–5 项和理由。03 台账只在用户要“追赶清单 / 完整 spec / 路线图”或 deep 档时才写。
- **计划轮**只交 00-README（前提、问题、计划）和必要的 eval 协议。两者不重复，README 只链接协议。
- **篇幅参考**：00-README 是很短的入口（standard 约 30–40 行）：结论要点、待确认问题、链接、覆盖率和没做到，不展开论证。竞品调研（01）和我方计划（02）两份正文保留；标准档 01 ≤ 300 行、02 ≤ 150 行。deep 档以完整为先，但仍然不重复。超出时先删重复内容和方法说明。
- **方法和流程说明不写进产出**。读者要的是结论和证据，不需要知道 skill 怎么运作。

脚本：

- `init_workspace.py`：建立或续用工作区（`--stage 0-3|G`）。
- `adoption_stats.py <kind:name>... --snapshot <dir>`：采用度和健康度数据，每轮存档后自动计算增速。
- `issue_stats.py <owner/repo>`：issue 健康度。
- `bench_summary.py`：汇总性能原始数据。
- `build_report.py <round> [--copy-media]`：把 00/01/03/04、性能汇总和 `report.json`（媒体样本）生成单页 report.html。页面支持标签筛选、两路分割线对比（100% 像素）、N 路并排、同步播放和逐帧、联动放大、lightbox、盲评与导出，状态保存在 URL 里。字段格式见脚本头部注释，验收清单见 examples/quality-compare-page.md。

用户只要方案或协议、还没授权开跑时，这一轮是**计划轮**。计划轮只交付 00-README，内容包括前提卡、待你确认的问题（附默认假设）、lane 计划和各 eval 协议草案。建工作区时给 `init_workspace.py` 加 `--plan`，就不会生成空的 01–03 模板；闸门同样加上 `--plan` 参数运行：前提未确认只报警告，但待确认的问题必须写在 00-README 里，不能只放在单独的文件里。

交付前运行闸门，有硬错不交付：

```bash
python3 scripts/check_round.py docs/peerscope/rounds/<round>/
```

它机械检查以下几项：

- 前提卡已确认。
- 每条结论都有证据等级。
- “领先 / 优势”有 E4 以上支撑；“更受欢迎”有 D2 以上支撑。
- 性能结论有 E5 原始数据。
- 台账字段完整，parity 已分类。
- 覆盖率已写。
- 没有把 pilot 写成定论。

闸门只抓机械疏漏；判断质量仍要你逐项看。

## 6. 停在哪里

调研和 eval 完成后停下，把判断和下一步选项交给用户。不要自动进入设计、实现或建站，不要擅自扩大范围。用户说“继续做 / 帮我补齐”时，再把追赶台账转成 issue/spec（可交给 specrail、implx、threads 等下游）。

## 不可妥协

- 没有实测就不说领先；没有来源就标推断；搜不到就写搜不到，并区分“未公开”和“不存在”。
- 不编造数据，不用 mock 数据充当竞品事实。
- 每条事实带链接和日期，源码引用固定 commit 和行号。
- 登录态、cookie、API key 不进证据目录和报告。
- 用户纠正过的口径写进 `state.json.rules`，下一轮沿用。
