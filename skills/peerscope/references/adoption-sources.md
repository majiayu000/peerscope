# 采用度、牵引力、项目健康度：数据源与找竞品 SOP

验证日期 2026-10-05（curl + 已登录 `gh` 实测）。大部分指标直接用 `scripts/adoption_stats.py <kind:name>... --snapshot <dir>` 取，它只调用下表里“已验证”的端点，每个数字都带 `source_url / window / caveat`。用 `--snapshot` 每轮存档，下一轮自动算增速；第三方仓库的 star 历史已拿不到，这是现在唯一可靠的增速口径。

对外请求不带用户身份：crates.io 等要求 User-Agent 的接口，用通用工具名（如 `peerscope-adoption/0.1`），不要填用户邮箱。

口径提醒：下载量包含 CI、镜像和依赖传递，不等于用户数。跨产品比较时要用同一口径，并写明窗口期。

## 0. 今天实测发现的三个大坑（会影响结论）

1. **第三方仓库的 GitHub stargazer 列表现在拿不到了。** `gh api repos/BurntSushi/ripgrep/stargazers` 返回 404，匿名请求返回 401。GraphQL 的 `stargazers{totalCount}` 对第三方仓库返回 0。同样的调用对自己拥有的仓库正常，能拿到 `starred_at`。`subscribers` 列表也是 404。推断：GitHub 把这两个列表收紧到只对仓库有权限者开放。这是从现象推出来的，我没找到官方公告。**结论：不要再自己翻 stargazers 来重建 star 曲线。** star 总数用 `stargazers_count` / `stargazerCount` 取，仍然准确。
2. **OSS Insight 基于事件的数据已经降级。** 它自己的 `data_quality` 字段写明：事件捕获量只剩基线的约 0.3%，`/v1/trends/repos` 从 2026-03-01 起返回空（`unavailable_since`）。stargazers/history 被标记为 `degraded`，只能当下界看。实测 ollama 截至 2026-10-01 的累计值是 150,902，而真实值是 182,218。它的总量端点 `/gh/repos/{owner}/{repo}/` 仍然准确。
3. **npm range 的时间范围和零值要分开核对。** 本次请求 `2020-01-01:2026-10-01`，返回序列从 2025-04-01 开始；先核对实际覆盖的日期。react 在 2026-09-07、09-08、09-15 返回了 0；单凭一个 0 不能判断是无人下载还是源数据异常。算日均时保留已报告的零值，如 `[0, 0, 3, 1]` 的日均是 `4/4 = 1`。缺日期或有独立证据确认缺报时，标为缺失并写明覆盖天数；只报已观测日均，不冒充完整周期。全期缺失时不报均值。

## 1. 主表

### 1.1 包下载 / 安装量

| 指标 | 来源 | 具体命令 / URL 模板 | 需要认证? | 已验证可用? | 坑 / 口径注意 |
|---|---|---|---|---|---|
| npm 周/月下载 | npm downloads API | `https://api.npmjs.org/downloads/point/{last-day\|last-week\|last-month}/{pkg}`；批量：`.../point/last-week/react,vue`；scoped 包直接写 `@scope/name` | 否 | 已验证（react 周 222,767,611；@anthropic-ai/sdk 周 52,856,837） | 包含 CI、镜像、依赖传递，不等于用户数。批量查询不支持 scoped 包，这是 npm 文档的说法，scoped 包要逐个查 |
| npm 日序列 | 同上 | `https://api.npmjs.org/downloads/range/{last-month\|YYYY-MM-DD:YYYY-MM-DD}/{pkg}` | 否 | 已验证 | 核对实际日期覆盖；区分返回 0、缺日期和已确认缺报（见 §0） |
| npm 分版本下载 | 同上 | `https://api.npmjs.org/versions/{pkg}/last-week` | 否 | 已验证 | 可以看新版本的迁移速度 |
| npm 元数据 | registry | `https://registry.npmjs.org/{pkg}/latest`，或不带 `/latest` 取全量（含 `time`，可算发版频率） | 否 | 已验证 | 全量文档可能有几 MB |
| PyPI 下载 | pypistats.org | `https://pypistats.org/api/packages/{pkg}/recent` → last_day/week/month；`.../overall?mirrors=false` → 180 天日序列；另有 `/python_major`、`/system` | 否 | 已验证（requests 月 1,186,076,091） | 只保留 180 天；默认包含镜像，要加 `mirrors=false`；限流较严，批量请求之间要 sleep |
| PyPI 全历史 | BigQuery `bigquery-public-data.pypi.file_downloads` | `SELECT COUNT(*) FROM \`bigquery-public-data.pypi.file_downloads\` WHERE file.project='x' AND DATE(timestamp) BETWEEN ...` | 是（GCP 项目） | 未验 | 按扫描量计费，必须带时间分区过滤 |
| PyPI 下载（pepy） | pepy.tech | `https://api.pepy.tech/api/v2/projects/{pkg}` | 是（API key） | 失败（401 No API Key） | 网页可以手看 |
| PyPI 元数据 | PyPI JSON | `https://pypi.org/pypi/{pkg}/json` | 否 | 已验证 | `releases` 的 key 和上传时间可以用来算发版频率 |
| crates 下载 | crates.io | `https://crates.io/api/v1/crates/{name}` → `crate.downloads` / `crate.recent_downloads`（90 天）；`.../downloads` → 按版本的日序列 | 否，但**必须带 User-Agent** | 已验证（serde 总 1,481,698,444，近 90 天 340,773,230） | 官方政策是每秒 1 次请求；日序列只有 90 天 |
| Docker Hub 拉取 | Docker Hub v2 | `https://hub.docker.com/v2/repositories/{ns}/{repo}/`（官方镜像 ns=`library`）→ `pull_count`、`star_count`、`last_updated` | 否 | 已验证（ollama/ollama 183,014,268） | 累计值，没有时间序列，要自己定期快照做差；自动更新和 CI 都会刷高拉取量 |
| Homebrew 安装 | formulae.brew.sh | 单个 formula：`https://formulae.brew.sh/api/formula/{name}.json` → `analytics.install / install_on_request`，分 30d/90d/365d；cask：`.../api/cask/{token}.json`；全榜：`.../api/analytics/install/30d.json`、`install-on-request/…`、`cask-install/…` | 否 | 已验证（ripgrep 30d 28,179，主动安装 20,732） | 只覆盖开启了 analytics 的用户；看 `install_on_request` 才能排除被依赖拉进来的安装；全榜里 count 是带千分位的字符串 |
| Go 模块 | proxy.golang.org / pkg.go.dev | `https://proxy.golang.org/{module}/@latest`、`/@v/list`；被引用数：抓 `https://pkg.go.dev/{module}?tab=importedby` 中的 "Known importers: N" | 否 | 已验证（cobra Known importers 195,884）；importedby 属部分（要解析 HTML） | Go 没有公开下载量；importers 统计的是包级，不是仓库级 |
| Maven | Maven Central | 搜索：`https://search.maven.org/solrsearch/select?q=g:{g}+AND+a:{a}&rows=1&wt=json`（实测时好时坏，一次超时）；`central.sonatype.com/api/internal/browse/...` 是内部 API | 否 | 部分 | **Maven Central 不公开下载量**，只有发布者自己能看。被依赖数改用 deps.dev |
| NuGet | NuGet search | `https://azuresearch-usnc.nuget.org/query?q=packageid:{id}` → `totalDownloads` | 否 | 已验证 | — |
| RubyGems | rubygems.org | `https://rubygems.org/api/v1/gems/{gem}.json` → `downloads`、`version_downloads` | 否 | 已验证（rails 796,406,655） | 累计值 |
| Packagist | packagist.org | `https://packagist.org/packages/{vendor}/{pkg}/stats.json` → total/monthly/daily | 否 | 已验证 | — |
| VS Code 扩展安装 | VS Marketplace gallery | `POST https://marketplace.visualstudio.com/_apis/public/gallery/extensionquery`，Header `Accept: application/json;api-version=3.0-preview.1`，Body `{"filters":[{"criteria":[{"filterType":7,"value":"publisher.ext"}]}],"flags":914}` → `statistics[]` 中的 install/averagerating/ratingcount/trendingweekly | 否 | 已验证（prettier install 72,056,309，评分 3.54，492 条） | 这是非公开 API，可能随时变；`install` 是累计值；`updateCount` 远大于安装量，不能当用户数 |
| Open VSX（Cursor/Windsurf 等 fork 的生态） | open-vsx.org | `https://open-vsx.org/api/{namespace}/{ext}` → `downloadCount`、`averageRating`、`reviewCount` | 否 | 已验证（prettier 9,347,611） | 和 VS Marketplace 是两个独立口径，不要相加后当成用户数 |
| Chrome 扩展用户 | Chrome Web Store 页面 | 抓 `https://chromewebstore.google.com/detail/{slug}/{id}`，正则匹配 `([0-9,]+\+?) users`、`([0-9.]+) out of 5`、`([0-9.,]+K?) ratings` | 否（要带浏览器 UA） | 部分（HTML 解析：uBO Lite 21,000,000 users，3.6K ratings） | 用户数是取整的周活，数值大时封顶显示为 "10,000,000+" 这类；没有 API |
| Firefox 扩展用户 | AMO API v5 | `https://addons.mozilla.org/api/v5/addons/addon/{slug-or-id}/` → `average_daily_users`、`weekly_downloads`、`ratings.count/average` | 否 | 已验证（uBlock Origin ADU 11,329,596） | 这是最干净的扩展 DAU 口径 |
| Hugging Face 模型 | HF Hub API | `https://huggingface.co/api/models/{org}/{model}?expand[]=downloads&expand[]=likes&expand[]=downloadsAllTime`；搜索：`/api/models?search=x&sort=downloads&direction=-1&limit=N`；Spaces 用 `/api/spaces?search=x&sort=likes` | 否（gated 模型的文件要认证，元数据不用） | 已验证（Llama-3.1-8B-Instruct 30 天 6,104,298，累计 188,082,440） | `downloads` 是近 30 天；量化版和镜像仓分散了下载量，比较时要汇总整个模型家族 |

### 1.2 反向依赖 / 实际使用

| 指标 | 来源 | 具体命令 / URL 模板 | 需要认证? | 已验证可用? | 坑 / 口径注意 |
|---|---|---|---|---|---|
| 依赖方数量（按版本） | deps.dev | `https://api.deps.dev/v3alpha/systems/{npm\|pypi\|cargo\|go\|maven\|nuget}/packages/{pkg}/versions/{ver}:dependents` → dependentCount/direct/indirect | 否 | 已验证（react@19.1.0 → 674） | **只统计依赖这一个具体版本的包**，所以数值很小；必须对比同一口径，或者改用 ecosyste.ms 的包级总数 |
| 包元数据 / 版本列表 | deps.dev | `https://api.deps.dev/v3/systems/{sys}/packages/{pkg}`；`.../versions/{ver}` 含 licenses、advisoryKeys | 否 | 已验证 | 包名要 URL 编码（例如 `@scope%2Fname`） |
| 项目画像 + Scorecard | deps.dev | `https://api.deps.dev/v3/projects/github.com%2F{owner}%2F{repo}` → stars/forks/openIssues/license/scorecard | 否 | 已验证 | scorecard 日期可能比 OpenSSF 晚几周（实测是 2026-08-24） |
| 依赖方总数 + 下载 + 排名 | ecosyste.ms packages | `https://packages.ecosyste.ms/api/v1/registries/{npmjs.org\|pypi.org\|crates.io\|proxy.golang.org\|...}/packages/{pkg}` → `downloads`、`downloads_period`、`dependent_packages_count`、`dependent_repos_count`、`docker_downloads_count`、`rankings.*`（百分位） | 否 | 已验证（react：依赖包 275,174，依赖仓库 2,830,385，排名百分位约 0.012） | **跨生态统一口径**，最适合做横向比较。repos/commits 两个子服务今天返回 402 Payment Required，只有 packages 可用 |
| 依赖方计数 | libraries.io | `https://libraries.io/api/{platform}/{pkg}` → `dependents_count`、`dependent_repos_count` | 文档写需要 `api_key`，实测不带 key 也返回 200 | 已验证（react 482,519 / 119,301） | `/dependents` 子端点返回 "Disabled for performance reasons"；数据更新慢，`repository_url` 可能是旧的 |
| GitHub "Used by" | GitHub 网页 | 抓 `https://github.com/{owner}/{repo}/network/dependents`，去掉标签后读 "N Repositories" / "N Packages" | 否（网页） | 部分（ollama-python 38,429 repos / 2,276 packages） | 没有 REST API（`repos/x/dependents` 返回 404）；只覆盖 GitHub 能解析的 manifest；对二进制或 CLI 工具几乎没意义 |
| 代码中的引用 | GitHub code search | `gh api 'search/code?q="from ollama import"+language:python' --jq .total_count` | 是（REST code search 必须认证） | 已验证（24000） | total_count 是近似值，有上限；每分钟 10 次 |
| 代码中的引用 | Sourcegraph | `https://sourcegraph.com/.api/search/stream?q=context:global+"..."+count:all&display=0` | 匿名可用 | 失败（实测 matchCount 0，之后 TLS 连接失败） | 公共索引现在不可靠，**不要作为证据** |

### 1.3 Star / 活跃度 / 健康度

| 指标 | 来源 | 具体命令 / URL 模板 | 需要认证? | 已验证可用? | 坑 / 口径注意 |
|---|---|---|---|---|---|
| Star / fork / watcher 总量 | GitHub REST | `gh api repos/{o}/{r} --jq '{stars:.stargazers_count,forks:.forks_count,subs:.subscribers_count,pushed:.pushed_at,created:.created_at}'` | 推荐认证 | 已验证（ollama 182,218 stars） | `open_issues_count` 包含 PR |
| 一次取齐多项计数 | GitHub GraphQL | `gh api graphql -f query='{repository(owner:"o",name:"r"){stargazerCount forkCount issues(states:OPEN){totalCount} pullRequests(states:OPEN){totalCount} releases{totalCount} defaultBranchRef{target{... on Commit{history(since:"<ISO>"){totalCount}}}}}}'` | 是 | 已验证（ollama 近 90 天 commit 299） | `stargazers{edges}` 对第三方仓库返回空（见 §0） |
| Star 历史曲线 | star-history.com | `https://api.star-history.com/svg?repos={o}/{r}&type=Date`（只出图） | 否 | 部分（能出 SVG；没有 JSON API，`/repos/..` 返回 404） | 底层依赖 stargazer 列表，在 §0 的限制下可能不准或停更。只能当插图用，不能当数据用 |
| Star 历史曲线 | OSS Insight | `https://api.ossinsight.io/v1/repos/{o}/{r}/stargazers/history/?per=month` | 否 | 部分（降级，只能当下界） | 用之前先读响应里的 `data_quality`。另有 `/stargazers/countries/`、`/organizations/`、`/issue_creators/`、`/pull_request_creators/history/` |
| 准确总量 | OSS Insight | `https://api.ossinsight.io/gh/repos/{o}/{r}/` | 否 | 已验证 | 等同于 GitHub repo 对象的代理 |
| Star 增速（替代方案） | 自建快照 | 每次运行把 `stargazers_count` 带上日期写进 assets/ 或证据目录，下次运行时做差 | — | — | 现在唯一可靠的增速口径；第一轮只能拿到总量 |
| 周 commit 趋势 | GitHub stats | [周 commit 趋势命令](#weekly-commits) | 是 | 已验证 | 第一次请求可能返回 202，表示正在计算，要重试；只覆盖默认分支 |
| 贡献者集中度 / bus factor | GitHub contributors | `gh api 'repos/{o}/{r}/contributors?per_page=100' --paginate --jq '.[].contributions'`，排序后累加，统计累计达到 50% 时用了几个人 | 是 | 已验证（ollama：451 人，50% 阈值 = 3 人） | 列表最多 500 人；按 commit 数计，忽略 review 和 issue。`stats/contributors` 只返回前 100 人。CHAOSS 对应的指标是 Contributor Absence Factor（原名 Bus Factor）和 Elephant Factor（按组织算） |
| 发版频率 / 资产下载 | GitHub releases | [发版频率 / 资产下载命令](#release-downloads) | 推荐认证 | 已验证（ollama v0.34.4 资产下载 2,400,838） | 资产下载数是二进制分发产品（CLI/桌面）最接近“安装量”的公开口径；要排除 rc/pre-release |
| Issue 健康度 | GitHub search | `gh api 'search/issues?q=repo:{o}/{r}+is:issue+created:>YYYY-MM-DD' --jq .total_count`；闭合时长和首次响应时间交给 skill 现有的 `scripts/issue_stats.py` | 是 | 已验证（ollama 近 30 天新开 issue 189） | search 每分钟 30 次；单次结果上限 1000 条 |
| 流量 / clone | GitHub traffic | `repos/{o}/{r}/traffic/views` | 需要 push 权限 | 失败（403） | 只能看自己的仓库 |
| 安全实践分 | OpenSSF Scorecard | `https://api.securityscorecards.dev/projects/github.com/{o}/{r}` → `score` 和 `checks[]`（Maintained、Code-Review、Signed-Releases…） | 否 | 已验证（react 7.3，日期 2026-10-05） | 只覆盖已被扫描的仓库，未覆盖的返回 404；`Maintained` 这一项可以当活跃度的旁证 |
| CHAOSS 指标定义 | chaoss.community/kb | `metric-time-to-first-response`、`metric-change-request-closure-ratio`、`metric-release-frequency`、`metric-contributor-absence-factor`、`metric-elephant-factor`、`metric-libyears` | — | 失败（curl 被 Cloudflare 403，要用浏览器看） | 只用来统一术语，本身不提供数据 |

### 1.4 闭源产品牵引力

| 指标 | 来源 | 具体命令 / URL 模板 | 需要认证? | 已验证可用? | 坑 / 口径注意 |
|---|---|---|---|---|---|
| iOS 评分数 / 评分 / 更新日期 | iTunes Lookup | `https://itunes.apple.com/lookup?id={appId}&country={cc}` → `userRatingCount`、`averageUserRating`、`currentVersionReleaseDate`、`version`；按名字查 id：`https://itunes.apple.com/search?term={q}&entity=software&limit=5&country={cc}` | 否 | 已验证（ChatGPT us 10,971,989 条评分，4.827） | 按国家分开统计；评分数只能当规模代理，不是下载量 |
| iOS 榜单排名 | Apple RSS | `https://rss.marketingtools.apple.com/api/v2/{cc}/apps/{top-free\|top-paid}/{10\|25\|50\|100}/apps.json` | 否 | 已验证 | 只有总榜，没有细分类目；要拿类目排名得用付费工具 |
| Android 安装档位 / 评论数 | Google Play 页面 | 抓 `https://play.google.com/store/apps/details?id={pkg}&hl=en&gl=us`，正则匹配 `"([0-9,]+)\+"`（安装档位）和 `>([0-9.]+[MKB]?) reviews` | 否 | 部分（ChatGPT 1B+ Downloads，约 63.2M reviews） | 安装量是档位（1B+ 这种），不是精确值；HTML 结构经常变；Python 可以用 `google-play-scraper` 包，但我没装、没验证 |
| 域名流量排名 | Tranco | `https://tranco-list.eu/api/ranks/domain/{domain}` → 每日 rank | 否 | 已验证（cursor.com 2026-10-04 排 3,323） | **这是免费、可脚本化的流量代理里最稳的一个**；数据由多个排名融合，只适合比较相对位置和走势 |
| 网站流量估算 | SimilarWeb | 网页 `https://www.similarweb.com/website/{domain}/`；`data.similarweb.com/api/v1/data?domain=` | 否 | 失败（网页返回 202 挑战页，data 端点 403） | 需要人工在浏览器里看免费的月访问量；估算误差大，引用时必须注明“SimilarWeb 估算 + 日期” |
| 搜索热度 | Google Trends | 人工打开 `https://trends.google.com/trends/explore?q=a,b&date=today%2012-m`；`/trends/api/explore` 匿名请求返回 429；`pytrends` 未安装（项目已归档） | 否 | 失败（脚本访问）；`/trending/rss?geo=US` 可用，但它只是当天热搜，跟这里无关 | 值是 0–100 的相对指数，每次最多 5 个词，要固定同一组词一起比；对品牌名歧义（如 cursor）要选 "Software" 类目 |
| Product Hunt | PH 网页 / GraphQL v2 | 网页 `https://www.producthunt.com/products/{slug}`，用 grep 取 `"followersCount":N`；API `POST https://api.producthunt.com/v2/api/graphql` | API 要 OAuth token | 部分（网页：cursor followers 65,771）；API 返回 401 | 网页里有多个 `reviewsCount`，分别属于同页其他产品，不要误取 |
| HN 讨论热度 | HN Algolia | `https://hn.algolia.com/api/v1/search?query={q}&tags=story&numericFilters=points%3E100&hitsPerPage=50` → `nbHits`；按时间用 `search_by_date` | 否 | 已验证（ollama 且 points>100 的 story 共 319 条） | `>` 必须编码成 `%3E`，否则返回 400 |
| Reddit 讨论 | Reddit JSON | `https://www.reddit.com/search.json?q=...` | 实际需要 OAuth | 失败（403/302） | 改用 skill 现有的社区搜索 lane（WebSearch `site:reddit.com`） |
| 定价 / 功能变化历史 | Wayback CDX | `https://web.archive.org/cdx/search/cdx?url={domain}/pricing&output=json&fl=timestamp,digest&filter=statuscode:200&collapse=digest`（只保留内容变化的快照）；按月取样用 `collapse=timestamp:6`；快照页面：`https://web.archive.org/web/{ts}/{url}` | 否 | 已验证（cursor.com/pricing 按月 27 个快照，2024-06 → 2026-10） | `archive.org/wayback/available` 今天连续返回 429；CDX 要限速（建议每秒不超过 1 次）；JS 渲染的定价页快照里可能没有价格 |
| 招聘规模 / 方向 | ATS 公开接口 | Greenhouse：`https://boards-api.greenhouse.io/v1/boards/{company}/jobs`；Ashby：`https://api.ashbyhq.com/posting-api/job-board/{company}`；Lever：`https://api.lever.co/v0/postings/{company}?mode=json` | 否 | 已验证（Greenhouse/Ashby 各返回几百个岗位）；Lever 对测试用的 slug 返回 `[]`（slug 不对，或公司不用 Lever） | 要先确认公司用哪个 ATS（看 careers 页面的链接）；岗位数代表扩张方向，不代表营收；用 title 和 department 聚类就能看出它在押注什么 |
| 融资 | Crunchbase | 网页 | 网页返回 403；API 付费 | 失败 | 改用新闻检索（WebSearch：`"{company}" raises Series`），并交叉核对公司博客或 SEC Form D（`efts.sec.gov` 没有验证） |

### 1.5 竞品发现源

| 来源 | 查询方式 | 已验证? | 备注 |
|---|---|---|---|
| GitHub topic / 关键词搜索 | [GitHub topic / 关键词搜索命令](#repository-search)；`q="{X} alternative"+in:description,readme` | 已验证（`topic:llm-inference stars:>1000` 共 64 个；"ollama alternative" 445 个） | 单次结果上限 1000；要用 `pushed:>` 过滤掉已经停更的项目 |
| awesome-* 列表 | `gh api 'search/repositories?q=topic:awesome+{kw}&sort=stars'`，再读 raw README：`https://raw.githubusercontent.com/{o}/{r}/HEAD/README.md` 并提取 GitHub 链接 | 已验证 | 质量参差，要按 star 数和更新时间排序 |
| ecosyste.ms 关键词 | `https://packages.ecosyste.ms/api/v1/keywords/{kw}`（未单独验证）；或者先查包，再看 `keywords_array` | 部分 | 跨注册表 |
| HF Hub | `/api/models?search=`、`/api/spaces?search=` | 已验证 | 适用于模型类产品 |
| HN Algolia | `query="{X} alternative"` 或 "Show HN" + 关键词 | 已验证 | 可以发现小众新项目 |
| Homebrew 全榜 | `analytics/cask-install/30d.json` 按关键词 grep | 已验证 | 适用于桌面或 CLI 品类 |
| alternativeto.net | 网页 `https://alternativeto.net/software/{slug}/` | 失败（curl 被 Cloudflare 拦截；要用浏览器或 WebSearch `site:alternativeto.net`） | 有 likes 数，可以当口碑代理 |
| There's An AI For That | 网页 `https://theresanaiforthat.com/s/{q}/` | 失败（Cloudflare 403） | 用浏览器或 WebSearch |
| Product Hunt 类目 | `https://www.producthunt.com/categories/{slug}` | 未单独验证（产品页能直接 curl） | 能抓到的话就 grep 产品 slug |
| 应用商店 | iTunes search API | 已验证 | 移动端品类 |
| 通用搜索 | WebSearch：`"{X} alternative"`、`"{X} vs"`、`best {category} 2026`、`site:reddit.com {X} alternative` | — | 交给 skill 已有的搜索 lane |

#### Weekly commits

```sh
gh api repos/{o}/{r}/stats/commit_activity --jq '.[-12:]|map(.total)'
```

#### Release downloads

```sh
gh api 'repos/{o}/{r}/releases?per_page=30' --jq '.[]|[.tag_name,.published_at,(.assets|map(.download_count)|add)]|@tsv'
```

#### Repository search

```sh
gh api 'search/repositories?q=topic:{t}+stars:>500&sort=stars&per_page=50' --jq '.items[]|[.full_name,.stargazers_count,.pushed_at,.description]|@tsv'
```

## 2. 竞品发现 SOP（目标 ≥10 个候选，每个都带类别标签）

输入：种子产品 X（1–3 个）和一句品类描述 C。

0. **先用网络搜索和 HN 找。** WebSearch `"{C}" tools 2026`、`{X} alternative`；HN Algolia `tags=show_hn` 加品类词。2026-10-06 的真实运行里，这两条找到了绝大多数玩家；GitHub 关键词搜索主要返回 awesome 列表这类噪音，只适合在已知名字后去确认仓库。
1. **定义品类词表。** 从 X 的 README 和官网提取 3–6 个关键词，加上 GitHub topics（`gh api repos/{o}/{r}/topics`）和 HF tags。
2. **GitHub topic 扫描。** 对每个 topic 运行 `search/repositories?q=topic:{t}+stars:>200+pushed:>{90天前}&sort=stars&per_page=30`，取前 10 个。标签：`OSS-直接竞品` 或 `OSS-相邻`。
3. **“alternative” 反查。** GitHub 搜 `"{X} alternative" in:description,readme`；HN Algolia 搜 `"{X} alternative"` 和 `Show HN {C}`。标签：`OSS-挑战者`。
4. **awesome 列表。** 搜 `topic:awesome {C}`，读前 2 个列表的 README，提取它们收录的链接；在 2 个列表里都出现的条目优先保留。
5. **包注册表反查。** 在 ecosyste.ms 或 npm/PyPI 上按关键词搜同类包，或者看 X 的依赖方里谁也在做同样的事。标签：`库/SDK 层`。
6. **闭源 / 商业候选。** WebSearch `"{X} vs"`、`best {C} tools 2026`、`site:alternativeto.net {X}`、`site:theresanaiforthat.com {C}`、`site:producthunt.com {C}`。标签：`闭源-SaaS` 或 `闭源-桌面`。
7. **平台方覆盖检查。** 查 OS、IDE、云厂商有没有内置同类功能（VS Code 内置、Apple 系统功能、各云厂商托管服务）。标签：`平台内置（潜在终结者）`。
8. **分发渠道补漏。** 按品类选查：VS Marketplace / Open VSX 关键词、Homebrew cask 榜 grep、App Store search、HF spaces。标签：`同渠道竞品`。
9. **去重与合并。** 同一个产品可能有 OSS 核心 + 云版 + 扩展三种形态，合并成一个实体。每个候选都要记录：名称、URL、类别标签、发现来源、一个采用度数字（用 §3 的脚本取）、最近活跃日期。
10. **截断与分层。** 按“同类别内采用度百分位 + 活跃度”排序，保留 ≥10 个，分成三层：直接竞品（≤5 个）、相邻或替代方案、已死或停更（`pushed_at` 超过 12 个月，作为失败反例保留，对应 dimensions.md D 中的「失败反例」）。

验收标准：≥10 个候选；至少覆盖 3 种类别标签；每个候选至少有一个采用度数字，并注明来源和日期。

