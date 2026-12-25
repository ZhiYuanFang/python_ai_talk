# Spec Delta

## ADDED Requirements

### Requirement: prediction 训练推理内部契约

Go 调用 `python-prediction` 的训练与推理请求 MUST 携带 `deviceNo`。训练与推理所用样本 MUST 限定为该宝宝按发生时刻最近 30 条非预约历史。推理响应 MUST 使用与基础待办对齐的事件字段（至少 `eventId`、`nextAt`），并 MAY 含 expect* 与结构化 `alerts`（`level`/`eventId`/`code`/`message`）。HTTP 失败时 Go MUST 视为 Pro 重算失败。若 CUD 已作废 Pro 待办，失败后 Pro Redis MUST 保持空或缺失，MUST NOT 用基础轨结果回填；若本次并非 CUD 作废之后的重算，MUST NOT 用空成功覆盖仍有效的既有 Pro Redis。

#### Scenario: 推理体含 deviceNo

- **WHEN** Go 请求某宝宝推理
- **THEN** 请求 MUST 含该 `deviceNo`
- **AND** 成功响应 MUST 能解析出事件级 `nextAt` 列表

#### Scenario: CUD 后推理失败保持空待办

- **WHEN** CUD 已清空 Pro imminent，随后 prediction 推理 HTTP 失败
- **THEN** Go MUST NOT 用基础轨列表写入 Pro 键

### Requirement: 内部预测 GET 可选 wxId

`GET /voice/internal/api/predict/imminent/pending` 与 `GET /voice/internal/api/predict/active-eta` MUST 继续接受 `deviceNo`。当查询带正 `wxId` 时，Go MUST 按该 wx 的已存选用轨返回对应数据（无记录默认基础；选用 Pro 但权益已失效则基础）；不带 `wxId` 时 MUST 返回基础轨。选用 Pro 且该轨键为空时，Go MUST 返回空列表，MUST NOT 回填基础轨。`python-ai-talk` 在持有正 `wxId` 时 MUST 传递该参数，MUST NOT 在 talk 侧按 Pro 权益改写选轨结果。

#### Scenario: 带 wxId 选轨

- **WHEN** talk 预测问答已知正 `wxId` 并请求 imminent GET
- **THEN** 请求 MUST 同时带 `deviceNo` 与 `wxId`

#### Scenario: 无 wxId 仍基础轨

- **WHEN** 内部 GET 仅带 `deviceNo`
- **THEN** 响应 MUST 为基础轨数据
- **AND** MUST NOT 因宝宝上存在其他 Pro 账号而改返 Pro 轨

#### Scenario: 已开通未选用仍基础轨

- **WHEN** 内部 GET 带正 `wxId`，该 wx 持有有效 Pro 但已存选用为基础或尚无记录
- **THEN** 响应 MUST 为基础轨数据

#### Scenario: 选用 Pro 且 Pro 键为空

- **WHEN** 内部 GET 带正 `wxId`，该 wx 已选用 Pro 且权益有效，但 Pro imminent 键为空
- **THEN** 响应 MUST 为空 events 列表
- **AND** MUST NOT 返回基础轨列表
