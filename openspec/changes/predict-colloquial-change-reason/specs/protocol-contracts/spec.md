# Spec Delta

## ADDED Requirements

### Requirement: prediction 白话原因内部契约

infer 与 deliver 成功时，每条带正 `nextAt` 的非预约叶与每条带正 `expectEndAt` 的进行中 ETA MUST 仍含原因对象。原因 `summary` MUST 为面向用户的白话句：有因素时 MUST 合成一句并保留钟点与事件名。结构化本来预计、综合因素与结论字段 MUST 仍可解析。旧客户端忽略 `summary` 时，原有时刻读取 MUST 仍可用。Python MUST NOT 因返回原因而写 Pro Redis。

#### Scenario: 成功叶子可解析白话 summary

- **WHEN** infer 或 deliver 成功且某非预约叶带正 `nextAt` 与原因
- **THEN** 该条 MUST 能解析出 `summary`
- **AND** 有综合因素时 `summary` MUST 含这些因素的钟点与事件名
- **AND** MUST 仍能解析出本来预计与当前 `nextAt`

#### Scenario: 成功 ETA 可解析白话 summary

- **WHEN** infer 或 deliver 成功且某进行中 ETA 带正 `expectEndAt` 与原因
- **THEN** 该条 MUST 能解析出 `summary`
- **AND** `summary` MUST NOT 含抽掉或变化多少秒
- **AND** MUST 仍能解析出 `expectEndAt`

### Requirement: Go 展示白话原因契约

Go 写回 MUST 把 Python 给出的叶子与 ETA 原因 `summary` 写入展示。快照与 Hub 总览 MUST 能读到该白话句。客户端展示 MUST 使用该白话原因，MUST NOT 被要求自己把因素钟点罗列成原因正文。旧客户端忽略 `summary` 时，原有 `nextAt` 与 expect 读取 MUST 仍可用。

#### Scenario: 写回后展示含白话原因

- **WHEN** Python 给出带白话 `summary` 的叶子或 ETA 原因，随后 Pro 写回成功
- **THEN** 展示 MUST 含该 `summary`
- **AND** Hub 总览 MUST 能读到该白话句

#### Scenario: 旧客户端仍可读叶子时刻

- **WHEN** 调用方只读取既有叶子 `eventId`、`nextAt` 与 expect
- **THEN** 这些字段 MUST 仍存在
- **AND** MUST NOT 因原因改成白话而无法读取 `nextAt`
