# observability

## Purpose

访问日志过滤、422 校验日志与其它可观测性约定的行为规格。 Keeps operational signals useful without drowning health probes.

<!-- migrated-from: access-log-filter, llm-request-payload-logging, llm-response-content-logging, request-validation-422-log -->

## Requirements

### Requirement: Health check access logs are silenced

The system SHALL NOT emit uvicorn access log records for HTTP requests whose path is `/v1/health`.

#### Scenario: Health probe does not appear in access log
- **WHEN** a client issues `GET /v1/health`
- **THEN** no access log line for that request SHALL be written by `uvicorn.access`

#### Scenario: Health probe still returns successfully
- **WHEN** a client issues `GET /v1/health`
- **THEN** the endpoint SHALL still return a successful health response (behavior and payload unchanged)

### Requirement: Non-health access logs are preserved

The system SHALL continue to emit uvicorn access log records for HTTP requests that are not health checks.

#### Scenario: Business API access log remains
- **WHEN** a client issues a request to a non-health API path (for example under `/v1/analyze`, `/v1/clinic`, `/v1/tip`, or `/v1/knowledge`)
- **THEN** an access log line for that request SHALL still be written by `uvicorn.access`

### Requirement: Filter applies on all app entrypoints

The access-log filter SHALL be active whenever a FastAPI application module that serves `/v1/health` is loaded. This includes `app.main`（`python -m app.main` / `uvicorn app.main:app`）and `prediction.main`（`uvicorn prediction.main:app` / Docker python-prediction）。The health-path filter SHALL be attached to the `uvicorn.access` logger before the service accepts traffic.

#### Scenario: Module import installs the filter on talk

- **WHEN** `app.main` is imported by uvicorn
- **THEN** the health-path filter SHALL be attached to the `uvicorn.access` logger before the service accepts traffic

#### Scenario: Module import installs the filter on prediction

- **WHEN** `prediction.main` is imported by uvicorn
- **THEN** the health-path filter SHALL be attached to the `uvicorn.access` logger before the service accepts traffic

#### Scenario: Prediction health probe does not appear in access log

- **WHEN** a client issues `GET /v1/health` against python-prediction
- **THEN** no access log line for that request SHALL be written by `uvicorn.access`
- **AND** the endpoint SHALL still return a successful health response

#### Scenario: Module import installs the filter
- **WHEN** `app.main` is imported by uvicorn
- **THEN** the health-path filter SHALL be attached to the `uvicorn.access` logger before the service accepts traffic


### Requirement: Log full LLM request payload at INFO

`LLMClient.invoke` 与 `LLMClient.stream` 在向模型发起请求之前，MUST 以 INFO 级别记录完整发送载荷，包括模型标识、系统提示词全文（若有）以及 messages 中每条消息的 role 与 content 全文。MUST NOT 在默认路径上截断正文。

#### Scenario: Invoke logs full payload before call

- **WHEN** 调用方执行 `llm_client.invoke` 且提供 `system_prompt` 与 `messages`
- **THEN** 系统 SHALL 在模型调用前输出 INFO 日志
- **AND** 该日志 SHALL 包含 provider、model name、完整 `system_prompt`、以及每条 message 的完整 content

#### Scenario: Stream logs full payload before stream

- **WHEN** 调用方执行 `llm_client.stream` 且提供 `system_prompt` 与 `messages`
- **THEN** 系统 SHALL 在流式调用开始前输出 INFO 日志
- **AND** 该日志 SHALL 包含与 invoke 同等完整的发送载荷字段
---
---

### Requirement: Log LLM invoke response content at INFO

`llm_client.invoke` 在成功获得模型回复后，SHALL 以 INFO 级别记录回复正文（`content`）全文，并带有可检索的分隔标记。

#### Scenario: Invoke logs full reply text

- **WHEN** 同步调用 LLM 成功返回非空或空字符串 content
- **THEN** 日志中 SHALL 出现包含该 content 的 INFO 记录（可用 BEGIN/END 包裹）

### Requirement: Log LLM stream accumulated answer at INFO

`llm_client.stream` 在流式迭代正常结束后，SHALL 以 INFO 级别记录本轮累积的回答正文一次；SHALL NOT 为每个 chunk 单独打印完整回复日志。

#### Scenario: Stream logs answer once after completion

- **WHEN** 流式调用正常消费完毕
- **THEN** 日志中 SHALL 出现一次包含累积回答正文的 INFO 记录

#### Scenario: Thinking not required in response log

- **WHEN** `thinking_enabled=true` 且流中产生 thinking 片段
- **THEN** 响应日志 SHALL 至少包含回答正文；thinking 全文 MAY 省略
---
---

### Requirement: 记录请求体校验失败摘要

当 FastAPI 因请求体/查询校验失败返回 422 时，服务 SHALL 记录一条 WARNING（或更高）级别日志，包含请求 path 与校验错误摘要（来自 `RequestValidationError.errors()`，可截断），以便区分缺字段与别名问题。

#### Scenario: Intent 422 可在服务日志中定位
- **WHEN** `POST /v1/analyze/intent` 因缺少必填字段或字段类型错误导致 422
- **THEN** 服务日志 SHALL 包含 path `/v1/analyze/intent`（或完整 path）以及至少一条错误位置/类型信息
- **AND** HTTP 响应仍为 422（行为不改变对外状态码）
---
---
