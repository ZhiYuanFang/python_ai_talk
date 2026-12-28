# Proposal

## Why

Go 不再拉取 infer 后回写 Pro 数字。`python-prediction` 必须在学习与推理后成为 Pro Redis 的权威写入方，并把展示经 Redis PUBLISH 交给 Go 转发。

## What Changes

- 新增内部 `POST /v1/internal/deliver`：校验内部密钥后学习、推理、合并预约、写 Pro 键、投延时 MQ、Refresh、PUBLISH。
- `infer`/`train`/`status` 仍不写 Redis，供语音问答与运维只读。
- 部署增加 Redis、Rabbit 管理 API、device/voice 基址。
- **BREAKING**：撤销「prediction MUST NOT 直写 Go Redis」；仅 deliver 路径可写 Pro 键。

## Capabilities

### New Capabilities

（无。）

### Modified Capabilities

- `prediction`：deliver 写 Pro 键；infer 仍可不写。
- `protocol-contracts`：deliver 内部契约。
- `runtime-platform`：prediction 容器注入 Redis/MQ 与兄弟仓基址。

## Impact

- `prediction/`：Redis/MQ/device/history/voice 客户端与 deliver 编排。
- Compose / Dockerfile 增加 redis 依赖与环境变量。
