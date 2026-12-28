# Design

## Context

见 proposal。infer 原先只返回 JSON，Go 负责写 Redis。

## Goals / Non-Goals

**Goals:** deliver 写 Pro 键并通知。infer 保持只读 JSON。
**Non-Goals:** 不做临近扇出；不对 App 开 SSE。

## Decisions

1. 新接口 `/v1/internal/deliver`，密钥与 train/infer 相同。
2. 键名与 Go cachekit 一致。
3. 延时发布走 Rabbit 管理 HTTP API，对齐 Go eventkit。
4. Redis 客户端支持单机与逗号集群 URL。

## Risks / Trade-offs

- [Redis/MQ 未配置] → deliver 失败；Go 通知失败只打日志，推送键保持空。
