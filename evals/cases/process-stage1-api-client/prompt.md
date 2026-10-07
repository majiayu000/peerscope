---
name: process-stage1-api-client
tags: ['process']
runs: 1
max_turns: 150
timeout_seconds: 3600
allowed_tools: [Bash, Read, Write, Edit, Glob, Grep, WebSearch, WebFetch, Skill]
---

我在做一个本地优先的 API 调试客户端（Tauri + Rust，还没开源），现在有：HTTP 请求、环境变量、集合导入（Postman v2.1）、请求历史。想知道和 Bruno、Hoppscotch、Insomnia、Yaak 这些比还差什么，下一步先补哪几个功能最值。别写代码，先给我结论。

最后请把你交付给我的全部正文（结论、对比、计划，含表格）合并写进当前目录的 REPORT.md，方便我转发。工作区和所有文件都放在当前目录下。
