# 样本：多站点真机浏览器走查——覆盖计数 + 一问题一行（PageLingo，2026-06-09）

来源：用户自己的 `page-lingo/docs/live-evidence/20260609-full-computeruse-audit/`（`issue-log.md` + `audit-matrix.json` + `real-chrome-results.json` + `screenshots/` 290 张）。以下 issue-log 为原文节选（原文英文，保留原样），`…` 表示删节；JSON 只摘键名和统计。

## 为什么这是好样本 / 用在什么时候 / 照抄什么、别照抄什么

- **好在**：先钉审计对象（commit + manifest 版本）和证据文件位置，再给分区覆盖汇总表；每个区都把 `pass / fail / env-block / manual-required / page-text-only` 分开计数，环境阻断不算产品 bug。
- **好在**：一个问题一行，每行挂 before/after 截图路径；首轮失败先重跑，重跑通过的明确写"Not opened as issues"，只把重跑仍失败的列为确认问题——防止把偶发当缺陷。
- **好在**：覆盖范围由机器可读矩阵（`scopeDefinition` + `totals`）定义，报告数字可以和矩阵对账。
- **用在**：阶段 2 的体验对照 / 兼容性 eval（eval-experience.md、eval-compat.md），尤其是"在 N 个真实站点/客户端上能不能用"。
- **照抄**：Summary 覆盖表、状态枚举、重跑规则、截图命名 `real-chrome-<group>-<id>-{before,after}.png`、敏感页裁剪/脱敏截图、"需要手工提供的 URL"单列、问题按根因 lane 拆分后再开 issue。
- **别照抄**：这是我方单产品走查，没有同站点跑竞品；peerscope 里要同一站点矩阵对竞品各跑一遍才能写"优势/缺口"，且最高 E4。登录态页面（X、Gmail）只截裁剪图，绝不把账号信息带进报告。

## 1. 文档头：审计对象 + 证据位置

```
# 2026-06-09 Full Real-Chrome Computer-Use Audit Issue Log

Repo commit audited: `fc3429fc…`
Post-audit fix already merged: PR #80 / commit `d58d4bf1…`, manifest `0.1.2`.

Evidence files:
- Matrix: `<path>/audit-matrix.json`
- Results: `<path>/real-chrome-results.json`
- Screenshots: `<path>/screenshots/` (290 PNG files)
```

## 2. 覆盖汇总表（原文 Summary）

| Area | Result |
| --- | --- |
| Public catalog | 41 pass, 5 env-block, 2 initial fail; rerun leaves only Adobe TV as confirmed product issue |
| Dynamic route/scroll/action scenarios | 20 pass |
| X authenticated surfaces | 19 pass, 1 env-block (`x/settings/account` excluded/sensitive route) |
| Gmail authenticated surfaces | inbox pass; thread and compose require user-supplied restorable URLs |
| Media/video surfaces | 3 pass, 7 fail, 3 page-text-only; requires issue split after root-cause review |

## 3. 覆盖范围的机器定义（audit-matrix.json 摘要）

```
scopeDefinition:
- All explicit live audit site catalog entries across presets, deduplicated by id.
- All dynamic route/scroll/action scenarios declared in scripts/live-dynamic-sites-audit.mjs.
- All Gmail surface scenarios …; thread/compose require authenticated restorable URLs or manual current-tab capture.
- All local rule ids and generated immersive rule files receive static inventory;
  only rules with explicit URLs receive live page screenshots.

totals: publicCatalogUnique 48 / coverageSites 19 / dynamicScenarios 20 / xSurfaceScenarios 20 /
        gmailSurfaceScenarios 3 / mediaCoreSites 5 / mediaOptionalSites 8 / localRules 28 / generatedRuleFiles 8
groups.<name>[]: id, label, url, waitMs, expectedRenderMode, (action | scroll | manualRequired | targetLang …)
```

结果文件每行一个 case（共 144 行），键：`id, group, url, status, issueCandidate, note, screenshots{before,after}, before{…}, translated{…}, restoreState, error`。`status` 取值：`PASS / FAIL / ENV_BLOCK / MANUAL_REQUIRED / PARTIAL_PAGE_TEXT_ONLY`。重跑单独成组（`publicFailRerun`、`dynamicBaseFailRerun`），不覆盖首轮结果。

按 group × status 统计（从 results 计算，节选）：

| group | PASS | FAIL | 其他 |
|---|---:|---:|---|
| publicCatalog | 41 | 2 | ENV_BLOCK 5 |
| publicFailRerun | 6 | 1 | — |
| xSurface | 19 | 0 | ENV_BLOCK 1 |
| gmailSurface | 1 | 0 | MANUAL_REQUIRED 2 |
| mediaSurface | 3 | 7 | PARTIAL_PAGE_TEXT_ONLY 3 |

## 4. 确认问题：一问题一节，证据 + 现象 + 修复 + 验证

```
### #79 / #80 - Adobe overlong page candidate rendered provider error wrappers
Status: fixed and merged.

Evidence:
- `screenshots/real-chrome-public-tv-adobe-stable-after.png`
- `screenshots/real-chrome-rerun-public-tv-adobe-after.png`
- Result row: `publicFailRerun` / `rerun-public-tv-adobe`

Observed before fix:
- `https://video.tv.adobe.com` redirected to `https://www.adobe.com/`.
- PageLingo rendered visible wrappers containing provider errors such as
  `Translation item ... exceeds max text length 5000Retry`.

Fix:
- Skip page and attribute candidates above `maxTextLength` before provider dispatch.
- Added regressions for paragraph and attribute overlong candidates.

Verification:
- `node tests/page-overlong-candidates.test.mjs`
- `node scripts/check-extension.mjs`
- `git diff --check`
```

## 5. 重跑通过的不开 issue；环境阻断单列

```
Not opened as issues:
- `public-championcross`: initial modal-close failure, rerun pass.
  - Evidence: `screenshots/real-chrome-rerun-public-championcross-after.png`
- early representative failures for Hacker News, GitHub, Hugging Face, Reddit, and YouTube: all rerun pass.
  - Evidence: `screenshots/real-chrome-rerun-hackernews-after.png`
  - Evidence: `screenshots/real-chrome-rerun-github-openai-python-after.png`

Environment blocks:
- StackOverflow Cloudflare/browser challenge.
- Zoom invalid meeting surface.
- Bing redirect loop.
```

登录态与手工项：

```
X authenticated surface coverage:
- 19 pass with cropped/redacted screenshots.
- `x-settings-account` is env-block / excluded sensitive route, not a product bug.

Gmail authenticated surface coverage:
- Inbox list pass with cropped/redacted screenshot:
  - `screenshots/real-chrome-gmailsurface-gmail-inbox-list-after-crop.png`
- Thread detail manual-required: Needs `PAGELINGO_GMAIL_THREAD_URL`.
```

## 6. 失败行：一行一个站点 + 现象 + 截图

```
Real Chrome media fail rows:
- Plyr native captions: visible English caption, no PageLingo subtitle overlay.
  - `screenshots/real-chrome-media-rerun-plyr-video-demo-after.png`
- Bilibili CJK DOM captions: no PageLingo subtitle/page evidence in current real Chrome pass;
  target language needs special handling (`en`) before classifying final product bug.
  - `screenshots/real-chrome-media-bilibili-public-cjk-dom-after.png`
- Vimeo player iframe: visible native caption, no PageLingo subtitle overlay.
  - `screenshots/real-chrome-media-vimeo-player-public-native-after.png`

Real Chrome page-text-only rows:
- Khan Academy: page text translated, no subtitle overlay.
  - `screenshots/real-chrome-media-khan-academy-public-native-after.png`
```

## 7. 先按根因拆 lane，再开 issue

```
Next issue split should wait for the three media research lanes:
- Native text-track lane: Plyr, YouTube timedtext, MediaElement, Vimeo, Wistia, Khan.
- DOM caption lane: Bilibili, JWPlayer, S3MediaVault.
- Real-Chrome audit harness lane: classify whether CUA-only activation caused false failures
  and propose a safe computer-use verification path.
```

最后一条值得注意：它怀疑"走查工具本身导致假失败"，把 harness 列成独立 lane——对应 peerscope 的"测试假象"反方向：失败也可能是测量假象，判定前要排除。

## 套到 peerscope 时的改法

| 原样本 | peerscope 版 |
|---|---|
| 单产品 × N 站点 | 我方 + 竞品 × 同一站点矩阵，同一天同一浏览器 |
| `PASS/FAIL/…` | 每格保留状态枚举，汇总成 `优势/持平/缺口/不可验证`，等级 E4 |
| 截图 `real-chrome-<group>-<id>-after.png` | `evidence/<product>/<group>-<id>-{before,after}.png` |
| issue-log Summary | 00-README 覆盖率声明（实机走查：P 个产品 × Q 个流程） |
