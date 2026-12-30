# 用户声音（VoC）信源、抽样与痛点聚类

## 0. 开工前先探活（必须做）

1. 跑 `opencli doctor`。浏览器扩展显示 MISSING 时，所有需要 cookie 的命令（reddit、twitter、grok、xiaohongshu、zhihu、jike、youtube、douyin 等）都不能用。
2. 对下面要用到的公开端点各发一次 curl。
3. 失败的信源写进覆盖表，标“失败 + 原因”，不能悄悄跳过。降级时要明确说出来，并请用户决定是否连上浏览器扩展。

**只调用只读子命令**：search、read、topic、replies、comments、note、subtitle、transcript、hot、latest。opencli 的 comment、like、follow、publish、reply、delete 等写操作一律不调用。

验证日期为 2026-10-05，“已验证”指在本机实际请求成功过。

| 信源 | 怎么查 | 状态 | 采样偏差 | 适合 |
|---|---|---|---|---|
| HN | `https://hn.algolia.com/api/v1/search?query=<q>&tags=story`；评论用 `tags=comment`；时间序用 `search_by_date`；过滤用 `numericFilters=points>100`；`opencli hackernews search` | 已验证 | 海外资深工程师，偏开源和隐私，负面声音被放大；对 C 端 AI 代表性弱 | 开发者工具、agent、infra |
| Reddit | `opencli reddit search/read`（需 cookie）；PullPush `https://api.pullpush.io/reddit/search/submission/?q=` 作补充 | 匿名 `search.json` 返回 403；PullPush 可用但相关性差 | 各版块文化差异大，长尾抱怨藏在评论深处 | 全部 |
| X | `opencli twitter search "<q>"`、`thread`；`opencli grok ask` 只用来找线索（E1），必须回溯到原帖 | 需扩展 | KOL 和营销噪音多，推荐算法不可复现 | AI 产品首发、KOL |
| Product Hunt | 产品页评论；API 需要 token | 无 token 时失败 | 发布日拉票，正面偏差很强；适合研究话术，不适合找痛点 | SaaS、AI 工具 |
| G2 / Capterra / TrustRadius | 网页（WebFetch 或 opencli-browser），按 M10 抓取 | 未验证 | B2B 采购视角；厂商用礼品卡激励评论；小众开发工具覆盖少 | B2B SaaS |
| App Store | 评分：`https://itunes.apple.com/lookup?id=<id>&country=<cc>`；评论：`https://itunes.apple.com/rss/customerreviews/page=<1-10>/id=<id>/sortby=mostrecent/xml?cc=<cc>` | 已验证。**要用 xml**，json 版返回 0 条 | 只能拿到近期约 500 条；差评用户更愿意写；按国家分区 | 移动端 |
| Google Play | 详情页 HTML 可以取到评论数和安装档位；评论正文要渲染页面或用 google-play-scraper | 详情页已验证 | 同 App Store | 移动端 |
| Chrome 商店 | `chromewebstore.google.com/detail/<id>`，需要浏览器渲染 | 部分验证 | 用户数是分档显示 | 浏览器插件 |
| GitHub | `gh search issues "<q>" --repo o/r --sort reactions`；`scripts/issue_stats.py` | 可用 | 只覆盖会提 issue 的人；“装不上”类问题被高估 | 开源 |
| YouTube | `opencli youtube search/comments/transcript` | 需扩展 | 教程和评测内容，含赞助 | AI 视频、桌面工具 |
| 小红书 | `opencli xiaohongshu search/note/comments`，或 `xiaohongshu` skill | 匿名请求 404 | 年轻、C 端用户，种草和软广密集 | AI 修图、视频、效率 |
| 抖音 | `douyin` skill（douyin-mcp：search_public、watch_comments） | 未验证 | 算法分发，评论短且情绪化 | AI 视频、C 端 |
| B站 | `https://api.bilibili.com/x/web-interface/search/all/v2?keyword=<q>`；`opencli bilibili comments/subtitle` | 搜索已验证 | 年轻、教程向，常见“求资源”类评论 | AI 绘图、开发教程 |
| 知乎 | `opencli zhihu …`（需 cookie） | 匿名请求 403 | 回答者常有利益相关 | 选型、对比 |
| V2EX | `https://www.v2ex.com/api/topics/hot.json`；全文搜索 `https://www.sov2ex.com/api/search?q=<q>&size=50` | 已验证 | 中国程序员，反感广告 | 开发者工具 |
| 即刻 | `opencli jike search/topic` | 需扩展 | 独立开发和 AI 创业圈，容易形成回音室 | AI 产品早期 |
| 少数派 | `site:sspai.com <q>` | 未验证 | 编辑筛选过的内容 | 效率、Mac 工具 |

采集 HN 用 `scripts/hn_voc.py`（带重试），不要每轮临时写脚本：临时脚本两次因为没有重试、shell 转义出错而丢数据。

## 抽样规则（写进 `evidence/voc-sample.md`）

1. **固定 4 组查询**：
   - `<产品名>`
   - `<产品名>` + 负面词（bug、slow、expensive、垃圾、退款、卡、收费、不好用）
   - `<产品名>` + alternative / vs / 替代 / 平替
   - `<品类词>` + 痛点词（不带产品名，用来找没被满足的需求）
2. **两路取样**：每个信源、每组查询在同一时间窗内分别取热度 Top-N 和最新 N（默认 N=20）。按该信源的帖子 ID 或规范化原帖 URL 合并两路，分别记两路实取条数和去重后的命中数 U；同帖被两路取到只算一次。此处数帖子，后续统计痛点时另数独立作者。
   - 仅当来源给出同一查询、时间窗和结果范围的准确总命中 T，且 0 < T、U ≤ T 时，报告 U/T。T 为 0 且 U 为 0 时写“无命中”；总数缺失、估算、封顶或与 U 矛盾时只报 U 和原因，不报百分比。各查询可能命中同一帖，不得相加各自的 T 来算整体覆盖率。
   - 例：热门和最新各取 20 帖，其中 15 帖相同，T=100 时覆盖 25/100（25%）。这只是取到的命中项比例，热门/最新都不是随机抽样，不能据此估算用户总体中的痛点发生率。
3. **时间窗**：默认最近 12 个月。抱怨如果对应的是两个大版本之前，标“可能已修复”。
4. **去重和剔除**：同一作者的多条只算 1 条；转载只算原帖。厂商账号、带 affiliate 链接的、标了广告或 #ad 的，标为 `vendor`，不计入结论。
5. **每条样本的字段**：`source, url, date, author_hash, lang, product, version?, quote(原文≤2句), engagement, stance, vendor?`。原话只存短摘录加链接，作者名做哈希处理，避免汇集个人信息。

## 聚类方法

1. **开放编码**：每条样本写一个痛点短语，格式是“动词 + 对象”，例如“导出带水印”。
2. **合并成簇**：簇名用用户自己的说法。每个簇至少 3 条样本、来自至少 2 个独立作者，不满足的放进“单例”。
3. **映射**：每个簇标上对应的维度（安装、上手、核心任务、质量、性能、价格、信任、支持）和漏斗层（认知、激活、留存、付费）。
4. **排序**：按四列分别排序，不合成总分：
   - 独立作者数
   - 流失级条数（提到退款、卸载、换成 X）
   - 跨平台数
   - 近 90 天的占比
5. **反向样本**：每个大簇找 1–2 条反驳或好评，避免只看到抱怨。
6. **判定**：竞品那边高频且严重、我方能用 eval 证明已解决的，标“机会”；还没验证的，标“待验证”。
7. **独立性**：多个 AI 总结出同一个簇不算独立证据，必须回到原帖重新计数。

## 输出（放在 01-competitor-research.md 的痛点一节）

```
### 信源覆盖
| 信源 | 查询串 | 总命中 T（准确/估算/封顶/未知） | 热门实取 | 最新实取 | 去重帖数 U | 覆盖 U/T 或原因 | 时间窗 | 工具/端点 | 成功? | 偏差备注 |
### 痛点簇
| # | 簇名 | 竞品 | 维度/漏斗层 | 独立作者数 | 流失级 | 平台分布 | 近90天占比 | 代表原话(≤2,链接+日期) | 反向样本 | 我方状态 | 判定 |
### 迁移信号
| 从 | 到 | 原因原话 | 链接 | 日期 |
### 单例与厂商自述（不计入结论）
```

证据等级：单条原帖是 D1/E3。成簇只用来整理线索；按上述规则抽样、去重后，簇内证据覆盖 ≥2 个平台、≥3 个独立作者，才达到 [D2](evidence.md)。未达门槛的簇保留为 D1，不据此判断用户更偏好哪一方。
