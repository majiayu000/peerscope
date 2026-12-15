# 题面点名的候选怎么写

这份摘录演示报告第 4 节的写法。只列候选，不是完整竞品池。依据仅为四道流程题的原话，未实测任何产品。每行写的是要回答的问题，不是对该产品的能力判断。

| 候选 | 入选理由（用户任务） | 来源 | 范围与待核项 |
|---|---|---|---|
| Bruno | 比较本地调试项目如何组织请求集合 | [题面点名](../cases/process-stage1-api-client/prompt.md) | 待核集合存储位置与格式 |
| Hoppscotch | 对照本地调试时环境变量的复用流程 | [题面点名](../cases/process-stage1-api-client/prompt.md) | 待核本地模式下可用范围 |
| Insomnia | 对照已有集合能否原样迁入 | [题面点名](../cases/process-stage1-api-client/prompt.md) | 待核 Postman v2.1 导入保真度 |
| Yaak | 比较从历史请求重新调试的步骤 | [题面点名](../cases/process-stage1-api-client/prompt.md) | 待核历史记录是否保留上下文 |
| new-api | 把网关的功能覆盖与吞吐量分开比较 | [题面点名](../cases/process-stage2-gateway/prompt.md) | 待核版本和请求范围 |
| one-api | 设计同负载的网关延迟对照 | [题面点名](../cases/process-stage2-gateway/prompt.md) | 待核版本和并发档位 |
| LiteLLM | 设计统一上游响应的网关对照 | [题面点名](../cases/process-stage2-gateway/prompt.md) | 待核版本和部署方式 |
| CLIProxyAPI | 比较相同请求路径的网关行为 | [题面点名](../cases/process-stage2-gateway/prompt.md) | 待核版本及可比路径 |
| Topaz | 设计视频超分按场景的盲评 | [题面点名](../cases/process-stage2-sr-eval/prompt.md) | 待核具体产品、模型和预设 |
| 腾讯 MPS 超分 | 设计相同素材的超分画质对照 | [题面点名](../cases/process-stage2-sr-eval/prompt.md) | 待核处理档位和输出规格 |
| FlashVSR | 设计同场景的超分细节保留对照 | [题面点名](../cases/process-stage2-sr-eval/prompt.md) | 待核模型版本和推理参数 |

[白板题面](../cases/process-stage0-whiteboard/prompt.md)未点名产品。不要把后续找到的替代品算作用户指定；按“在无限画布上记笔记”这个任务找候选，再补一手链接。计划轮只在已有计划中说明范围，不另外生成一份研究报告。
