# Spec Delta

## ADDED Requirements

### Requirement: 预测推演关闭根 SHALL 按宝宝上报并持久化

已登录客户端 MUST 能按 `deviceNo` 上报当前关闭推演的根 `eventId` 全量集合。Go MUST 按宝宝覆盖写入该集合，MUST NOT 按 `wxId` 分存。空列表 MUST 表示全部根推演开启。上报成功且该宝宝仍有有效 Pro 绑定时，Go MUST 异步通知 prediction `deliver` 且 `mutation=none`，MUST NOT 等待 Python 完成才返回上报 HTTP。未登录 MUST 拒绝。

#### Scenario: 关闭根上报后触发 Pro 重写

- **WHEN** 已登录用户关闭某根推演并成功上报该宝宝关闭集合
- **THEN** Go MUST 持久化该集合
- **AND** MUST 异步通知 deliver 且不得把这次当成新增学习

#### Scenario: 空集合表示全部开启

- **WHEN** 客户端上报关闭集合为空
- **THEN** Go MUST 将该宝宝视为无关闭根
- **AND** 随后 deliver 写键 MUST NOT 仅因关闭集合丢掉已算出的开启桶

### Requirement: deliver 写 Pro 键 SHALL 读取关闭根集合

`python-prediction` 在 deliver 成功写 Pro pending、展示快照与 alerts 前 MUST 读取该宝宝已存关闭根集合。读取失败时 MUST 视为本次写键失败，MUST NOT 把未过滤的全量结果当成已按关闭集合处理。`alerts` MUST NOT 含 `code=overdue`。

#### Scenario: 写键结果不含关闭根

- **WHEN** 该宝宝关闭集合含营养品根，且推理本可给出其子桶时刻
- **THEN** 成功 deliver 后的 Pro pending 与展示 `events` MUST NOT 含该根或其子桶
- **AND** `alerts` MUST NOT 含这些 `eventId`

#### Scenario: 预警契约不再出现 overdue

- **WHEN** 某桶 `nextAt` 已过期且 deliver 成功
- **THEN** 写入的 `alerts` MUST NOT 含 `code=overdue`

## MODIFIED Requirements

### Requirement: prediction 在线学习内部契约

Go 调用 prediction 学习或推理 MUST 携带 `deviceNo`，并 MUST 区分新增、改删/补记与只读推理。新增 MUST 增量学习后推理。改删或补记 MUST 按 ML 窗内近 1000 条非预约重建后推理。只读推理 MUST NOT 把旧权重视为已吸收新记录。成功响应 MUST 含桶级 `eventId` 与正 `nextAt`，非合并有把握时含 expect，并含 `activeEtas` 与 `alerts`。`alerts` MUST NOT 含 `code=overdue`。MUST NOT 表示后台重训，MUST NOT 再回调重训完成。`nextAt` 与非合并 expect MUST 与历史量级一致，MUST NOT 固定加 60 秒或用个位数占位。HTTP 失败时 Go MUST 视为重算失败；CUD 后失败时 Pro Redis MUST 保持空，MUST NOT 用基础轨回填。关推演触发的 deliver MUST 使用 `mutation=none`。

#### Scenario: 新增通知走增量学习

- **WHEN** Go 通知某宝宝新建一条非预约并请求更新预测
- **THEN** 请求 MUST 能识别为新增
- **AND** 请求 MUST 含该条 `historyId`、`eventId`、用量或用时所需字段与起止时刻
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

#### Scenario: 成功 alerts 不含 overdue

- **WHEN** infer 或 deliver 成功且返回 `alerts`
- **THEN** 列表中 MUST NOT 出现 `code=overdue`

### Requirement: prediction deliver 内部契约

Go 调用 `POST /v1/internal/deliver` MUST 携带 `deviceNo` 与内部密钥。请求 MAY 含 `mutation`（create|update|delete|ensure|switch|none）、`createdNonAppointment` 与正 `wxId`。当 `mutation=create` 且本次为非预约新增时，请求 MUST 携带该条学习所需字段：`historyId`、`eventId`、`eventNumber`、`startTime`、`endTime`。无密钥 MUST 拒绝。成功写回后若带正 `wxId`，prediction MUST 再调 voice after-write，且该调用 MUST NOT 要求 prediction 自己写 Go 业务库。deliver 成功后的展示通知 MUST 仍 PUBLISH `app:predict:pro:notify`。关/开推演后的 deliver MUST 使用 `mutation=none`，MUST NOT 要求携带历史行字段。

#### Scenario: 切轨送达带 wxId

- **WHEN** Go 因切到 Pro 且结果为空通知 deliver 并带正 `wxId`
- **THEN** prediction MUST 在写回成功后通知 voice after-write
- **AND** MUST NOT 自行对用户扇出临近提醒

#### Scenario: 新增送达携带该条记录

- **WHEN** Go 在非预约 history 新增成功后通知 deliver
- **THEN** 请求 MUST 含该条 `historyId`、`eventId`、`eventNumber`、`startTime` 与 `endTime`
- **AND** prediction MUST 能仅凭该条完成增量学习，而不再为这一条去翻页拉 history

#### Scenario: 关推演送达为只读推理

- **WHEN** Go 在关闭根集合写入成功后通知 deliver
- **THEN** 请求 MUST 能识别为 `mutation=none`
- **AND** MUST NOT 要求携带 `historyId` 等新增学习字段
