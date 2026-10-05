# 样本：同机性能对照协议 + 结果汇总（Rekey vs Agent Vault / KeyFence，2026-10-05）

来源：用户自己的 Rekey 对比证据目录 `<path>/competitive-comparison-20261005/` 下的 `coordinator/benchmark-protocol.md`（测试前固定的协议）与 `comparison.md`（汇总报告）。以下为原文节选与压缩，`…` 表示删节。

## 为什么这是好样本 / 用在什么时候 / 照抄什么、别照抄什么

- **好在**：协议在测试**之前**写定（固定 SHA、fixture、负载档、并发、轮次、指标、公平性），事后发现的问题写进"实际测量与边界修正"，而不是悄悄改协议。
- **好在**：有整批作废的诚实记录——`baseline` 因 fixture/计时定义问题整批排除、`optimized-v1` 因 VM 镜像 I/O 干扰整批排除，原始日志都保留；只用 `baseline-v2` / `optimized-v2`。
- **好在**：结果给绝对值 + 样本数（"3.289ms / 192/192"），失败写"无成功 / 0/192"而不是把失败延迟当速度；优化后仍慢于竞品就直说。
- **好在**：把"相同负载 ≠ 相同安全保证"写进协议：不能为了更快而减掉审计、反射封口、签名验证或 KDF 参数。
- **用在**：任何 eval 性能基准（E5）；尤其是"我方有安全/持久化开销、竞品没有"的不对称对比。
- **别照抄**：它没有按 SKILL 的 `bench_summary.py` 格式落盘，也没有在汇总表里逐格打 `优势/持平/缺口`；新报告用脚本汇总并在每个场景行加判定词和 `[E5]`。

## 1. 协议骨架（benchmark-protocol.md，测试前固定）

```
# 竞品源码与性能对比协议（测试前固定）
日期 / 我方固定 commit / 直接竞品 vs 邻近参照 / 目标 / 不能等同于胜出的东西（测试数、语言、新闻、README）
## 功能证据        每项：实现文件+行号、default/实验/收费范围、定向测试命令和结果；闭源不可核查保留未知
## 同机测试        1–10 条规则（下节）
## 实际测量与边界修正   有效批次、作废批次、计时截停点、host 噪声、adapter 与发布版差异
## 结论标准        功能不算总分；性能只比同场景同 host 同保障的本次实测
```

## 2. 协议要点（压缩自"同机测试"10 条）

| 项 | 本次取值 |
|---|---|
| 固定版本 | 每个 git SHA 固定；优化构建；记录 dirty patch / harness hash。Rekey main `043a0206…`、Agent Vault `872578e4…`、KeyFence `672cdefc…` |
| 运行链路 | 三者都跑 production 的授权/注入/transport/返回链；harness 只提供显式状态目录、测试根 CA、已知 TLS fixture 端点；证书验证保持开启 |
| 隔离 | 不改 HOME、不导入系统 CA、不用真实 provider/Key、不动现有 daemon/保险库/登录项/配置 |
| fixture | 同一合成 TLS upstream、相同 JSON/SSE 内容、统一合成假 secret、相同负载脚本与测量定义 |
| 冷热分离 | 编译不计；初始化/KDF/审批单独记录；warm latency 与冷启动分开 |
| 负载档 | 响应 1 KiB / 64 KiB / 1 MiB / 4 MiB × 模式 非流式 / text SSE / tool SSE；另测 reflection 拒绝、历史账本 0/1k/10k/100k |
| 并发 | c1 / c4 / c16 / c64 |
| 轮次 | warmup 后 ≥3 个独立轮次；保留每请求原始延迟/首字节/总时间/状态/响应长度 |
| 指标 | p50/p95/p99、成功率、真实 completed 吞吐、RSS；"不同循环中的强制等待不能充当最大吞吐" |
| 串行 | 只串行跑压力测量，其他线程停止 build/probe 后才开始；记录 host 其他负载 |
| 公平性 | 相同负载 ≠ 相同安全保证；durable audit/fail-closed 与竞品异步/日志审计分开说明；默认与附加配置分别标；不能减掉审计/反射/签名验证来宣布更快 |
| 测量定义 | 首字节以 HTTP 头/正文区分；流必须完整读到终端；response size 定义为 wire bytes，压缩关闭 |

## 3. 节选：实际测量与边界修正（原文）

> 有效基线为 `baseline-v2`：432 cells，64 attempts/cell，3 balanced independent rounds；普通/文本 SSE/tool SSE × 1KiB/64KiB/1MiB/4MiB × c1/c4/c16/c64 × 3产品。每个 cell fresh server/state，先4次小响应 warmup；每次客户端连接新建并要求 Connection:close，所以"服务已初始化"不意味着客户端 TLS/CONNECT 或上游池连接已预热。

> 最初 `baseline` 全批因 fixture tool JSON 和计时定义问题被排除，原始日志保留于 baseline-excluded.json。v2 延迟在完整 body read 后、客户端 hash/JSON 验证前截停；closed-loop throughput 的整轮墙钟仍包含 Python 验证与 GIL，因此不宣称 broker 最大容量。完整成功响应的 SHA256 已事后逐项核对 fixture，0 mismatch…

> 同机 M3 Max/128GiB、macOS26.5.1；其他用户进程仍运行，保存每cell前 host load，不声明隔离专机。64 attempts/round 的单轮 p99接近max，最终合并192 attempts，同时保留各轮波动；RSS50ms采样不是精确峰值。AgentVault默认20RPS/burst200，fresh每cell仅64+warmup，不证明持续负载限速或稳态吞吐；Rekey单session并发上限4，c16/c64单独作为容量行为，拒绝不能计吞吐。

可比/不可比的写法（从原文归纳的清单）：

- **可比**：同 host、同 fixture、同测量截停点、TLS 验证均开启、完整读完 body 且 SHA256 与 fixture 一致的成功响应。
- **不可比、单列**：Rekey 单 session cap4 下 c16/c64 的拒绝（容量行为，不计吞吐）；竞品默认限速（短批不证明长期限速）；OpenBao / 1Password 没有等价 HTTP 代执行场景，"不能编造对它们的排名"；KDF 参数不同的解锁时间，"不因竞品使用不同参数而给出无意义的'更快'排名"。
- **不外推**：毫秒差异不外推到所有使用情景；测试 adapter pin 了上游地址，不据此宣称公网筛选测试通过；adapter 与已发布 CLI 字节不一致要写明。

## 4. 节选：结果汇总（comparison.md "基线性能"）

> 3 modes × 4 wire sizes × c1/c4/c16/c64 × 3产品 × 3轮，共432 cells、27,648 attempts。…下表为 c1，三轮合并192次；延迟在 body 完整读完、Python本地验证前停止。只计算完整有效无反射响应的成功吞吐。

| 场景 | Rekey 成功 p95 / 完成 | Agent Vault 成功 p95 / 完成 | KeyFence 成功 p95 / 完成 |
|---|---|---|---|
| 1KiB JSON | 3.289ms / 192/192 | 1.694ms / 192/192 | 2.685ms / 192/192 |
| 4MiB JSON | 207.907ms / 192/192 | 7.810ms / 192/192 | 8.456ms / 192/192 |
| 1KiB text SSE | 4.751ms / 192/192 | 2.118ms / 192/192 | 2.931ms / 192/192 |
| 4MiB text SSE | 无成功 / 0/192 | 11.319ms / 192/192 | 12.995ms / 192/192 |
| 4MiB tool SSE | 无成功 / 0/192 | 13.072ms / 192/192 | 14.477ms / 192/192 |

> Rekey 4MiB SSE 触发 aggregate retained-memory 限额，text 中断/工具502；属于可接受响应规模的差距，不把失败延迟当速度。…各轮波动、c4/16/64、p50/p99/首字节/RSS、每次 status/error 与 raw 样本全部保留。

独立小测（各 20 samples，单列不进矩阵）：

> 生产 ledger store…每次 admission+settle 合计 p95：初始0条0.534ms、1k条10.541ms、10k条107.257ms、100k条1059.562ms。…实测与O(N)源码一致。索引或双 totals cache 不能代替完整性证明。
> 生产64MiB/3pass KDF锁定后解锁20 samples，p50 100.817ms、p95 113.060ms…不可用降低KDF参数或把固定安全成本移出统计来宣布更快。

## 5. 节选：优化后复测怎么写

> 本轮只对确切扫描瓶颈做最小改动…保留所有编码投影、Zeroizing、header/chunk/限额、signature与audit。新增必要等价和4MiB反射位置回归。

> 优化后的有效批次为 `optimized-v2`，再次432 cells、27,648 attempts、完整成功body SHA256 0 mismatch；三轮均保持原安全保障。`optimized-v1` 因本线程创建VM时短暂镜像转换产生I/O干扰整批排除，日志保留…两套有效数据共55,296 attempts。

> 4MiB JSON p95从207.907降到20.601ms，约10.09倍；短批成功吞吐从4.83增到47.14req/s。这是扫描瓶颈改进，不是全产品胜出：同轮该场景仍慢于两个直接竞品，小响应未显示提升；4MiB SSE、单session cap4、长历史ledger与功能差距均未修复。

## 6. 节选：功能侧怎么配合（comparison.md "主要能力差异"，节选 3/11 行）

| 能力 | Rekey 当前 default / lab | 竞品源码中的实质能力 |
|---|---|---|
| 持久审计失败 | default execution.started 在解密前提交，失败 worker fault | AV BatchSink best effort、KeyFence Encode error 忽略，probe 验证执行继续；OpenBao request audit gating 有真实实现，不能笼统说 Rekey 唯一 fail-closed |
| SSH / Git / agent | 未实现 SSH action、agent、SSH CA 或 Git key signing | KeyFence SSH exec bastion；OpenBao SSH OTP/CA/multi-issuer；1Password SSH agent/Git signing 文档与公开集成面 |
| HA | snapshot/standby/DR 与 bounded Docker external fence 参考；无自动 HA | AV PostgreSQL storage 是 source-only，不自动证明 HA；OpenBao 同集群 Raft/leader/read standby 有实现 |

> 完整逐项矩阵…AgentVault57、KeyFence44、OpenBao59、1Password81，共241个对方能力主题。当前 Rekey inventory 有 85 项：54 implemented、9 partial、22 absent…这是主题盘点，不是等价功能数量或胜率。

## 7. 节选：结论标准与产物清单

> 功能不算总分：逐项优势/持平/缺口/不可验证。性能只比较同场景、同host、同保障说明的本次实测；必须给绝对值和样本数，不能用旧版debug数据替代release，不能把毫秒差异外推所有使用情景。

产物目录结构（照抄）：协议与 fixture/驱动/汇总脚本（`benchmark-protocol.md`、`environment.json`、`tls_fixture.py`、`measure.py`、`run_matrix.py`、`aggregate.py`）；每个有效批次一个 `measured/<batch>/matrix.md + aggregate.json + r1/r2/r3 raw cells`；作废批次 `*-excluded.json` 说明原因；基线二进制 `sha256.json`、优化 patch；集成与 lane 日志。
