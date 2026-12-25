# Spec Delta

## REMOVED Requirements

### Requirement: prediction 训练推理内部契约

**Reason**: 样本窗口与学习方式改为按宝宝在线学习，不再按最近 30 条混合历史训推。
**Migration**: 以「prediction 在线学习内部契约」为准。

### Requirement: prediction 按桶训练推理内部契约

**Reason**: 学习不再按预测桶切样本；契约须区分新增增量学习与改删重建。
**Migration**: 以「prediction 在线学习内部契约」为准。

## ADDED Requirements

### Requirement: prediction 在线学习内部契约

Go 调用 prediction 学习或推理 MUST 携带 `deviceNo`，并 MUST 能区分本次是新增非预约、修改/删除/补记，还是无历史变动的只读推理。新增时 prediction MUST 做增量学习后推理。改删或补记时 prediction MUST 按近 100 条非预约重建后推理。只读推理 MUST NOT 把旧模型权重视为已吸收新记录。推理成功响应 MUST 含桶级 `eventId` 与正 `nextAt`；非合并有把握时 MUST 含 expect；MUST 含 `activeEtas`（可空列表）与结构化 `alerts`。HTTP 失败时 Go MUST 视为 Pro 重算失败。CUD 已作废 Pro 待办后失败，Pro Redis MUST 保持空，MUST NOT 用基础轨回填。

#### Scenario: 新增通知走增量学习

- **WHEN** Go 通知某宝宝新建一条非预约并请求更新预测
- **THEN** 请求 MUST 能识别为新增
- **AND** 成功响应 MUST 能解析出事件级 `nextAt` 列表

#### Scenario: 改删通知走重建

- **WHEN** Go 通知某宝宝修改或删除历史并请求更新预测
- **THEN** 请求 MUST 能识别为改删或补记
- **AND** MUST NOT 被当成仅新增一条的增量学习

#### Scenario: CUD 后推理失败保持空待办

- **WHEN** CUD 已清空 Pro imminent，随后 prediction 推理 HTTP 失败
- **THEN** Go MUST NOT 用基础轨列表写入 Pro 键
