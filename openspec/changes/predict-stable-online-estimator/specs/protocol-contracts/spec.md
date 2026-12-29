# Spec Delta

## MODIFIED Requirements

### Requirement: prediction 在线学习内部契约

Go 调用 prediction 学习或推理 MUST 携带 `deviceNo`，并 MUST 能区分本次是新增非预约、修改/删除/补记，还是无历史变动的只读推理。新增时 prediction MUST 做增量学习后推理。改删或补记时 prediction MUST 按近 100 条非预约重建后推理。只读推理 MUST NOT 把旧模型权重视为已吸收新记录。推理成功响应 MUST 含桶级 `eventId` 与正 `nextAt`；非合并有把握时 MUST 含 expect；MUST 含 `activeEtas`（可空列表）与结构化 `alerts`。推理成功响应 MUST NOT 表示已启动后台重训。prediction MUST NOT 在推理返回后再向 voice 发送重训完成回调。成功给出的 `nextAt` MUST 来自当前在线模型对该桶的间隔，MUST NOT 在该桶历史间隔明显长于 1 分钟时固定为上次发生时刻之后 60 秒。非合并 expect 在有把握时 MUST 与该宝宝已观察用时或用量同一量级，MUST NOT 用个位数秒或个位数用量占位。HTTP 失败时 Go MUST 视为 Pro 重算失败。CUD 已作废 Pro 待办后失败，Pro Redis MUST 保持空，MUST NOT 用基础轨回填。

#### Scenario: 新增通知走增量学习

- **WHEN** Go 通知某宝宝新建一条非预约并请求更新预测
- **THEN** 请求 MUST 能识别为新增
- **AND** 成功响应 MUST 能解析出事件级 `nextAt` 列表
- **AND** 成功响应 MUST NOT 表示已启动后台重训

#### Scenario: 改删通知走重建

- **WHEN** Go 通知某宝宝修改或删除历史并请求更新预测
- **THEN** 请求 MUST 能识别为改删或补记
- **AND** MUST NOT 被当成仅新增一条的增量学习

#### Scenario: CUD 后推理失败保持空待办

- **WHEN** CUD 已清空 Pro imminent，随后 prediction 推理 HTTP 失败
- **THEN** Go MUST NOT 用基础轨列表写入 Pro 键

#### Scenario: 推理结束后不再回调重训完成

- **WHEN** prediction 完成一次成功的新增学习与推理
- **THEN** prediction MUST NOT 再向 voice 发送重训完成回调

#### Scenario: 成功响应不再给出加一分钟占位

- **WHEN** 该宝宝喂养或睡眠间隔多为数小时，且 infer 或 deliver 后的成功预测可读
- **THEN** 对应事件的 `nextAt` MUST 明显晚于上次发生时刻之后 60 秒
- **AND** 非合并 expect 若存在，MUST NOT 为个位数秒或个位数用量
