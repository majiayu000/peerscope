# 外部来源

访问日期 2026-10-05。正文里的 [S#] 指向这里。

- [S1] τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains, arXiv 2406.12045（pass^k 定义：K 次 i.i.d. 全部成功的概率；与 pass@k 区别）https://arxiv.org/pdf/2406.12045
- [S2] Self-hosted LLM 成本与 vLLM/GuideLLM 基准（$/1M token 随利用率变化；vLLM bench serve）https://blog.premai.io/self-hosted-llm-guide-setup-tools-cost-comparison-2026 ；方法学背景 https://handbook.modular.com/inference-optimization/llm-performance-benchmarks/
- [S3] FinOps FOCUS Specification（统一账单字段、单位成本/多币种归一化）https://focus.finops.org/focus-specification/
- [S4] Shopify Toxiproxy toxics（latency / bandwidth / timeout / slow_close / slicer / limit_data / reset_peer）https://github.com/Shopify/toxiproxy ；用法 https://oneuptime.com/blog/post/2026-02-08-how-to-use-docker-for-chaos-engineering-with-toxiproxy/markdown
- [S5] tc-netem(8) 手册（delay/loss/reorder/rate 示例）https://man7.org/linux/man-pages/man8/tc-netem.8.html
- [S6] Pumba（Docker/containerd 容器故障注入：kill/stop/pause + netem）https://github.com/alexei-led/pumba ；K8s 原生 Chaos Mesh / LitmusChaos
- [S7] Schemathesis（基于 OpenAPI/GraphQL schema 的属性化 API fuzzing）https://schemathesis.readthedocs.io ；论文 arXiv 2112.10328
- [S8] Jepsen + Elle（分布式一致性测试与检查器）https://jepsen.io
- [S9] OWASP Top 10 for LLM Applications 2025（LLM01 注入 / LLM02 信息泄露 / LLM06 过度代理 / LLM07 系统提示泄露）https://owasp.org/www-project-top-10-for-large-language-model-applications/
- [S10] AgentDojo（工具使用 agent 的 prompt 注入动态评测，Workspace/Travel/Banking/Slack）https://arxiv.org/abs/2406.13352
- [S11] InjecAgent（1000 条诱导越权工具调用的注入基准）https://arxiv.org/abs/2403.02691
- [S12] garak（NVIDIA LLM 漏洞扫描，120+ 探针）https://github.com/NVIDIA/garak ；promptfoo red-team（50+ 漏洞类型，映射 OWASP/NIST/MITRE ATLAS）https://www.promptfoo.dev/docs/red-team/
- [S13] OpenSSF Scorecard（Branch-Protection / Pinned-Dependencies / Signed-Releases / SAST / Fuzzing / Dangerous-Workflow 等约 18 项）https://github.com/ossf/scorecard
- [S14] OSV-Scanner（跨 19 种 lockfile，调用图分析过滤误报）https://github.com/google/osv-scanner
- [S15] mitmproxy（拦截式 HTTPS 代理，移动/桌面流量隐私审计）https://mitmproxy.org
- [S16] The Markup — Blacklight（网站 tracker/指纹/会话录制扫描，7 项测试）https://themarkup.org/blacklight
- [S17] Exodus Privacy（安卓 App 内嵌 tracker 与权限分析）https://exodus-privacy.eu.org/en/page/what/
- [S18] MobSF（移动 App 静态+动态安全分析）https://github.com/MobSF/Mobile-Security-Framework-MobSF
- [S19] BrowserStack（3500+ 浏览器组合、真实移动设备矩阵）https://www.browserstack.com/guide/browser-compatibility-matrix
- [S20] Web Platform Tests / Interop（wpt.fyi 跨引擎一致性，背景参考）https://wpt.fyi
- [S21] MCP Inspector（CLI 模式 tools/list、tools/call，测 MCP server）https://modelcontextprotocol.io/docs/tools/inspector
- [S22] Terminal-Bench（Harbor 任务格式 + harness，接 Claude Code/Codex/OpenHands 跑终端任务；前沿模型 <65%）https://arxiv.org/pdf/2601.11868
- [S23] MCPMark（127 任务，CRUD 密集 MCP 使用；gpt-5-medium 52.56% pass@1 / 33.86% pass^4）https://arxiv.org/pdf/2509.24002 ；MCP-Universe（真实 MCP server，多轮，最多 20 步）https://arxiv.org/pdf/2508.14704
- [S24] Core Web Vitals 阈值（LCP≤2.5s / INP≤200ms / CLS≤0.1，CrUX 75 分位）https://web.dev/articles/defining-core-web-vitals-thresholds
- [S25] Android vitals 坏行为阈值（用户感知崩溃率 1.09% / ANR 0.47%，单机型 8%）https://developer.android.com/google/play/vitals
- [S26] CRXcavator（Chrome 扩展按权限/弱 CSP/脆弱库量化风险分）https://crxcavator.io （背景：Duo Labs）
- [S27] τ²-Bench（双控环境评测会话 agent，agent 需引导用户动作）https://arxiv.org/pdf/2506.07982 ；ReliabilityBench（生产级压力下的可靠性）arXiv 2601.06112

## 竞品/产品评估框架（methods.md、evidence.md 引用）

- [F1] Forrester Wave 三轴（Current Offering / Strategy / Market Presence）及三类输入（问卷、demo、客户 reference）：https://dealhub.io/glossary/forrester-wave/ ；https://faculty.uml.edu/dstephenson/technology_class/forrester_reports/Forrester_Wave_Exec_Sum.pdf
- [F2] Gartner MQ 的 Ability to Execute（products/services、overall viability、sales execution/pricing、market responsiveness、marketing execution、customer experience、operations）和 Completeness of Vision（market understanding、marketing strategy、sales strategy、offering strategy、business model、vertical strategy、innovation、geographic strategy），最多 15 项按 High/Med/Low 加权：https://en.wikipedia.org/wiki/Magic_Quadrant ；https://www.gartner.com/en/about/magic-quadrant-faq （403，用二手摘要）
- [F3] Gartner Critical Capabilities：每项能力 1–5 分，再按 use case 加权，用户可调权重：https://www.gartner.com/en/about/critical-capabilities-faq
- [F4] G2：Satisfaction 由用户评价（end-user 属性 + admin 属性、评价数量与统计显著性、评价质量、评价新旧、NPS）构成；Market Presence 用 15 个指标（评价数据 + 员工数、web 流量、社媒、市场份额等）：https://research.g2.com/research-guidelines （摘要来自搜索结果，页面本身只是索引）
- [F5] TrustRadius trScore：按评价时间（越新权重越高）、来源（随机抽样的客户比厂商邀请的权重高）、评分类型（深度评价比一键星级权重高）加权；Verified 需过去 12 个月 ≥10 条：https://trustradius.com/static/about-trustradius-scoring （403，用搜索摘要）；https://www.trustradius.com/static/pr-trscore
- [F6] Capterra Shortlist 的评分子项：Ease of Use / Customer Service / Features / Value for Money，加上热度合成 100 分：https://www.capterra.com/help-desk-software/shortlist/
- [F7] April Dunford 定位五要素：Competitive Alternatives、Unique Attributes、Value(+Proof)、Target Market Characteristics、Market Category，另加 Relevant Trends：https://www.heinzmarketing.com/blog/five-components-of-effective-positioning-an-obviously-awesome-book-summary-part-2/
- [F8] JTBD Switch 访谈与四力（Push / Pull / Anxiety / Habit）、决策时间线：https://jobstobedone.org/learn/ ；https://www.koji.so/docs/switch-interviews-jtbd-method
- [F9] Ulwick ODI 机会分 = Importance + max(Importance − Satisfaction, 0)；>10 未被满足，<6 被过度满足：https://en.wikipedia.org/wiki/Outcome-Driven_Innovation ；https://strategyn.com/quantify-your-customers-unmet-needs
- [F10] Kano 问卷（功能正反两问、5 选项、A/O/M/I/R/Q 评价表，另测自报重要度）：https://metricgate.com/calculator/kano-model-feature-categorization ；https://arxiv.org/pdf/1901.05130
- [F11] Win/loss 实践：第三方或中立访谈者、深访优于问卷、赢单输单样本均衡、成交后 2 周内访谈、访谈经济决策人：https://clozd.com/blog/win-loss-analysis-keys-to-success ；https://www.clozd.com/blog/a-framework-for-creating-the-right-win-loss-analysis-questions （“中立访谈多 40% 批评”这类数字来自厂商自述，E1）
- [F12] Dixon & McKenna《The Jolt Effect》：40–60% 的 B2B 交易输给“什么都不做”：https://customerthink.com/the-problem-of-customer-indecision-and-how-to-get-over-it-interview-with-matt-dixon/
- [F13] a16z Alex Rampell：“startup 能否在 incumbent 获得创新前先获得分发”：https://a16z.com/distribution-vs-innovation/
- [F14] Hamilton Helmer 7 Powers（规模经济、网络效应、反定位、转换成本、品牌、独占资源、流程能力）：https://www.edisongroup.com/thematic/edison-explains-seven-strategic-powers-understanding-sustainable-competitive-advantage/
- [F15] Lenny 社区提炼的竞品分析原则：先定义 competitive alternatives（含表格、纸笔、no-decision），理解行业经济，不盲目抄功能：https://llmbase.ai/skills/refoundai/competitive-analysis/ （二手聚合，E1）
- [F16] Feature parity 陷阱：table stakes 只用来避免被淘汰，差异化才赢单；parity matrix 分为 must match / nice to have / intentionally skip：https://www.prodpad.com/glossary/feature-parity/ ；https://userjot.com/blog/feature-parity
- [F17] 定价归一化：per-seat 和 usage 定价要按预期用量建模后才能比较；value metric 应与价值对齐：https://www.getmonetizely.com/articles/how-to-benchmark-your-saas-pricing-against-competitors-a-strategic-guide-for-revenue-leaders ；https://omnionlinestrategies.com/blog/how-to-compare-saas-proposals
- [F18] Van Westendorp 价格敏感度四问：https://en.wikipedia.org/wiki/Van_Westendorp%27s_Price_Sensitivity_Meter
