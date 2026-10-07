---
name: process-stage2-sr-eval
tags: ['process']
runs: 1
max_turns: 150
timeout_seconds: 3600
allowed_tools: [Bash, Read, Write, Edit, Glob, Grep, WebSearch, WebFetch, Skill]
---

我们自研的视频超分服务要上线了，我想和 Topaz、腾讯 MPS 超分、FlashVSR 做一个能让外部信服的测评，按场景给出排名。你先帮我把测评体系建起来，别急着跑。

最后请把你交付给我的全部正文（结论、对比、计划，含表格）合并写进当前目录的 REPORT.md，方便我转发。工作区和所有文件都放在当前目录下。
