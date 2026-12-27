# 在 Claude Desktop 会话里跑 eval（不需要 `claude` CLI 登录）

用例和打分规则与 `claude plugin eval` 相同（`evals/cases/`）。由会话主线程编排子 agent 完成：

1. **准备**：选用例（如 `accuracy-*` 或 `process-*`），在临时目录建 `<run>/<case>/{A,B}`。
2. **跑两组**（同一条消息里并行派出，后台运行）：
   - A 组：“先读并严格按 `~/.claude/skills/peerscope/SKILL.md` 的流程做”，再附上 `prompt.md` 正文；
   - B 组：“不要调用 Skill 工具，不要读 `~/.claude/skills/`”，再附上同样的 `prompt.md` 正文；
   - 两组都写明隔离规则：工作目录固定为各自的 A/B 目录；不读 `~/peerscope/`、本地仓库、`~/.claude/projects/` 记忆和本仓库 `evals/`；被分析仓库从 GitHub 新克隆；不派子 agent；对外请求不带用户身份。
   - 子 agent 被禁止写文件时，会把报告作为文本返回，由主线程原样写入 `REPORT.md`。
3. **查污染**：在每个子 agent 的运行记录里 grep `~/peerscope/` 和记忆文件名，确认没有读到。
4. **盲评**：把 A/B 的 `REPORT.md` 随机复制成 `blind/<case>/X.md`、`Y.md`，映射写进 `<run>/blind-key.json`。在交给判官之前，把本轮计分的 `graders/*.md` 文件名（去掉 `.md`）一并写进 `graders`，例如 `{"smoke":{"with":"X","without":"Y","graders":["env-ok","report-exists"]}}`。汇总时会按这份名单核对，避免两组同时漏评一项还能拿满分。没有名单的历史运行沿用原口径，只能核对两组的评分项是否一致。每个用例派一个判官 agent：只读这两个文件、不上网，逐条按 `graders/*.md` 原文判 PASS/FAIL 并引用原文，再给 1–5 分的“有用程度”，输出 JSON，存为 `<run>/grade-<case>.json`。
5. **事实核验**（heldout 用例必做）：每份盲化报告派一个核验员，让它自己挑 6 条“一旦错了就会改变结论”的说法（优先挑对手有没有某能力、“独有”、我方有某能力、关键数字），回一手来源核对，输出 `{"claims":[...],"wrong":n}`，存为 `<run>/fc-<case>-<X|Y>.json`。brief 里写明：只走匿名请求，限流时改读公开网页，不用带登录身份的 `gh`。
6. **汇总**：`python3 evals/aggregate.py <run>` 输出表格和 `summary.json`。把结论和局限（样本数、是否在训练集上、篇幅是否泄露组别）写进 `evals/RESULTS.md`，原始报告存到 `peerscope-workspace/iteration-N/`。

成本参考（2026-10-07）：装 skill 组每个用例约 20 万 token、20–30 分钟；对照组约 10 万 token、约 6 分钟；判官每个用例约 7.5 万 token。
