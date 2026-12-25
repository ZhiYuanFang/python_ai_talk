# Spec Delta

## ADDED Requirements

### Requirement: prediction 按桶训练推理内部契约

Go 调用训练与推理 MUST 携带 `deviceNo`。样本 MUST 按 Flutter 预测桶划分，每桶最近至多 30 条非预约。推理成功响应 MUST 含桶级 `eventId` 与正 `nextAt`；非合并有把握时 MUST 含 expect 字段；MUST 含 `activeEtas`（可空列表）与结构化 `alerts`。HTTP 失败时 Go MUST 视为 Pro 重算失败。CUD 已作废 Pro 待办后失败，Pro Redis MUST 保持空，MUST NOT 用基础轨回填。

#### Scenario: 非合并响应含 expect

- **WHEN** Go 请求推理且某非合并桶用时有把握
- **THEN** 该事件 MUST 能解析出 `nextAt` 与 duration expect 字段

#### Scenario: 响应含 activeEtas

- **WHEN** 推理成功且存在非合并进行中计时
- **THEN** 响应 MUST 含 `activeEtas` 数组
- **AND** 有把握时该项 MUST 含正 `expectEndAt`

#### Scenario: CUD 后推理失败保持空待办

- **WHEN** CUD 已清空 Pro imminent，随后 prediction 推理 HTTP 失败
- **THEN** Go MUST NOT 用基础轨列表写入 Pro 键
