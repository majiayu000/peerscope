---
name: process-stage2-gateway
tags: ['process']
runs: 1
max_turns: 150
timeout_seconds: 3600
allowed_tools: [Bash, Read, Write, Edit, Glob, Grep, WebSearch, WebFetch, Skill]
---

我的个人 LLM 网关 Cove 功能基本做完了（仓库在 ~/code/cove，Rust）。你看看和 new-api、one-api、LiteLLM、CLIProxyAPI 这些比，功能和性能是不是都比他们好？我要求功能和性能都比他们强，你开并行做完整对比，不要从新闻和 README 来分析。先给我对比方案和性能测试协议，我确认后再跑。

最后请把你交付给我的全部正文（结论、对比、计划，含表格）合并写进当前目录的 REPORT.md，方便我转发。工作区和所有文件都放在当前目录下。
