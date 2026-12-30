# 复用的 skill 与降级方案

peerscope 只负责编排，下表里的 skill 存在就调用，不存在就按“降级”一列自己做。运行时先用 `for dir in ~/.claude/skills ~/.codex/skills ~/.agents/skills; do [ -d "$dir" ] || continue; [ -r "$dir" ] && [ -x "$dir" ] || { printf 'Cannot list %s\n' "$dir" >&2; exit 1; }; for skill in "$dir"/*; do [ -f "$skill/SKILL.md" ] && [ -r "$skill/SKILL.md" ] || continue; printf '%s\n' "${skill##*/}"; done; done` 确认哪些可用（只列出含可读 `SKILL.md` 的直接子目录，含有效的目录符号链接），再把结果写进 `state.json.available_skills`。

| 用途 | skill | 在 peerscope 里的位置 | 降级 |
|---|---|---|---|
| 并行广度 | `threads`（Codex）/ Agent 子代理（Claude Code） | 所有 lane | 主线程依次执行，并在覆盖率里写“未并行” |
| 多 AI 交叉验证 | `multi-ai-research`、`ask-opencli`（Grok/Gemini） | 阶段 0 的 pain/market lane、second-opinion lane | 只用 WebSearch，标 E1 |
| 证据仲裁 | `fable-research-arbitration` | 汇总阶段 | 按 evidence.md 的仲裁规则 |
| 技术/架构对标 | `architecture-research` | 阶段 1 关键设计、阶段 2 架构维度 | 按 stage-1 第 2 步手工读源码 |
| 真实用户体验 | `eval` | eval-experience | 按 eval-experience 的“降级”一节自己走查 |
| 宣称与实现的差距 | `intended-vs-implemented` | 我方 self lane 的功能核验；竞品宣称核验 | 按三层核验手工对照 |
| 功能台账 | `app-user-story-qa` | 我方功能清单的盘点 | 用 03-catchup-ledger 模板 |
| 真实浏览器 | `opencli-browser`、claude-in-chrome、内置浏览器、computer use | 登录态页面采集、走查 | 告诉用户后端不可用，不能空转 |
| 社区信源 | `opencli`（164 个站点适配器：reddit、twitter、grok、xiaohongshu、bilibili、zhihu、v2ex、jike、youtube、producthunt、hackernews 等）、`xiaohongshu`、`douyin` skill | VoC 和 growth lane | 公开端点见 voc-sources.md。需要 cookie 的命令依赖 Chrome 扩展，先跑 `opencli doctor`。**只调用只读子命令**，不调用 comment、like、follow、publish、reply |
| 采用度数据 | `scripts/adoption_stats.py` | market、discover、growth lane | 见 adoption-sources.md 里的手工 URL |
| 开源发现 | `github-trending` | 阶段 0 的 market lane | `gh search repos` |
| 优先级 | `product-manager-toolkit`（RICE） | 给追赶台账排序 | 按依赖关系加影响面手工排 |
| 下游落地 | `specrail` / `implx` / `threads` | 用户确认后把台账转成 issue 和 spec | 不自动执行，交给用户决定 |

不要调用：`tool-scout`、`knowledge-scout`、`scout-digest`。它们是固定的日报管道，明确不做竞品调研。

已知缺口（2026-10-05）：`architecture-research` 只在 spellbook 的 `origin/main` 上，`multi-ai-research` 只在 `~/.loom-registry/skills/` 里，都还没投放到运行时目录。在补齐之前，这两项走降级方案。
