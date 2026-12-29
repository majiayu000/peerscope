# eval 兼容性：真实客户端矩阵，逐格 pass/partial/fail

要回答的问题：**在真实的客户端、SDK、IDE、agent、浏览器、操作系统组合下，我方和竞品分别能不能用、哪里只能用一半？**

文档里的“支持 X”是声明（E2），不是事实。兼容性必须在真实组合上实测。

## 1. 先建矩阵（和用户确认覆盖面）

写到 `rounds/<r>/eval/compat/PROTOCOL.md`：

- **轴**：按产品形态选（见 product-types.md）。常见轴——
  - SDK / 语言绑定：官方 + 主流社区 SDK 的版本
  - IDE / 编辑器 / agent 宿主：VS Code、JetBrains、Claude Code、Codex、Cursor 等
  - 浏览器 × 引擎：Chrome/Edge(Blink)、Firefox(Gecko)、Safari(WebKit)，各最近 2 个大版本 + 一个旧 LTS
  - OS：macOS / Windows / 主流 Linux 发行版；移动端 iOS / Android 的 N 和 N-1
  - 协议 / 格式版本：API 版本、文件格式版本、协议层（例如 MCP 的 stdio / SSE / streamable-http）
- **代表性任务**：每个格子跑同一个“最小可用流程”（装上 → 完成一次核心操作），不是只看“能连上”。
- **判定档**：`pass`（核心流程全过）/ `partial`（能用但有缺陷：降级、需 workaround、次要功能缺失）/ `fail`（核心流程走不通）/ `n/a`（该组合不适用）/ `untested`（适用，但尚无实测结果）。partial 或 untested 要写清缺什么。

## 2. 取证

| 轴 | 真实客户端来源 |
|---|---|
| 浏览器 × 引擎 | 真机 + BrowserStack 类云真机（3500+ 组合、真实移动设备）[S19]；Web 标准一致性可参考 wpt.fyi / Interop 的 WPT 结果作为背景（E2），但产品本身仍要自测 [S20] |
| OS / 设备 | 本地真机 + VM + 云设备农场；移动端覆盖 N / N-1 |
| SDK / 语言 | 每个 SDK 跑官方 quickstart 到第一个成功调用，记录版本与卡点 |
| IDE / agent 宿主 | 在真实宿主里装插件/连接，跑一次真实任务 |
| MCP / 协议 | 用 MCP Inspector 的 CLI 模式对每种 transport 跑 `tools/list` + 一次 `tools/call` [S21] |

每格记 `eval/compat/raw/<product>/<axis-combo>.json`：`{product, version, client, client_version, os, result:"pass|partial|fail|n/a|untested", missing:"", workaround:"", evidence:"screenshot/log path", tested_at}`。

## 3. 报告

- 主矩阵：产品为列，客户端组合为行，每格保留原状态，未测和不适用分开显示；partial/fail 说明原因。
- 判定：同一格我方 pass 而竞品 partial/fail → `优势`；比较支持广度时，只在双方都适用且已实测的同一组组合内计数。单边未测的格子只说明覆盖缺口，不能判为产品优势。
- 证据等级：实测 E4；仅文档声明的组合标 E2 且单独成表，不与实测混排。
- 写覆盖率：N 为适用格数（排除 n/a），M 为实测格数（pass、partial、fail）。报告 M/N、未测 N−M 和 n/a 格数；N=0 时不报百分比。

## 4. 做不到时

- 拿不到某设备/某 OS：记 `untested` 并写原因，不写 pass、fail 或 n/a；区分“未测”和“不支持”。
- 闭源无对应客户端：只能按文档 E2，标清楚。

> [S#] 来源见 [sources.md](sources.md)。
