# Spec Delta

## ADDED Requirements

### Requirement: Pro ML 历史窗 Redis 契约

Go MUST 为有效 Pro 宝宝维护专用 Redis 窗，内容为去掉预约后按发生时刻最近最多 1000 条非预约。该键 MUST 无 TTL。`python-prediction` MUST 只读该窗取训推样本。该宝宝已无任何有效 Pro 绑定，或宝宝号迁移时，Go MUST 立刻删除对应窗。窗 miss 时 Go MUST 能回源 MySQL 重建一次。

#### Scenario: 切 Pro 或开通后窗可读

- **WHEN** 宝宝完成 Pro 开通 ensure，或用户切到 Pro 且需要训推
- **THEN** 随后 Python 读取该宝宝 ML 窗 MUST 能得到当时近最多 1000 条非预约
- **AND** MUST NOT 要求 Python 自己打 history 分页库预热

#### Scenario: Pro 到期立刻删窗

- **WHEN** 该宝宝全部绑定 wx 均已无有效 Pro
- **THEN** Go MUST 删除该宝宝 ML 窗
- **AND** MUST NOT 继续保留该无 TTL 键

### Requirement: history 全量 list 缓存与翻页 Redis 契约

`history:record:list:{deviceNo}` MUST 缓存该宝宝含预约的全量历史，TTL MUST 为 6 小时。`GET /device/history/api/list` 与 `GET /device/history/api/v2/list` MUST 优先读该缓存，命中后在服务端按既有分页、时间过滤与 `id` 倒序切页。HTTP 路径、字段、分页参数与响应形状 MUST 保持不变。缓存 miss 时 MUST 回源 MySQL 并回填。

#### Scenario: 翻页命中缓存不再按页打库

- **WHEN** 该宝宝全量 list 缓存仍有效，客户端请求 v1 或 v2 list 的某一页
- **THEN** 响应 MUST 与按库分页相同的当前页与 total
- **AND** MUST NOT 为该次命中再按页查询 MySQL

#### Scenario: 缓存未命中回源并回填

- **WHEN** 全量 list 缓存不存在，客户端请求 v1 或 v2 list
- **THEN** 系统 MUST 从 MySQL 取得权威历史并回填缓存
- **AND** 响应 MUST 仍返回该次请求对应的分页结果

## MODIFIED Requirements

### Requirement: prediction 在线学习内部契约

Go 调用 prediction 学习或推理 MUST 携带 `deviceNo`，并 MUST 区分新增、改删/补记与只读推理。新增 MUST 增量学习后推理。改删或补记 MUST 按 ML 窗内近 1000 条非预约重建后推理。只读推理 MUST NOT 把旧权重视为已吸收新记录。成功响应 MUST 含桶级 `eventId` 与正 `nextAt`，非合并有把握时含 expect，并含 `activeEtas` 与 `alerts`。MUST NOT 表示后台重训，MUST NOT 再回调重训完成。`nextAt` 与非合并 expect MUST 与历史量级一致，MUST NOT 固定加 60 秒或用个位数占位。HTTP 失败时 Go MUST 视为重算失败；CUD 后失败时 Pro Redis MUST 保持空，MUST NOT 用基础轨回填。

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

### Requirement: prediction deliver 内部契约

Go 调用 `POST /v1/internal/deliver` MUST 携带 `deviceNo` 与内部密钥。请求 MAY 含 `mutation`（create|update|delete|ensure|switch）、`createdNonAppointment` 与正 `wxId`。当 `mutation=create` 且本次为非预约新增时，请求 MUST 携带该条学习所需字段：`historyId`、`eventId`、`eventNumber`、`startTime`、`endTime`。无密钥 MUST 拒绝。成功写回后若带正 `wxId`，prediction MUST 再调 voice after-write，且该调用 MUST NOT 要求 prediction 自己写 Go 业务库。deliver 成功后的展示通知 MUST 仍 PUBLISH `app:predict:pro:notify`。

#### Scenario: 切轨送达带 wxId

- **WHEN** Go 因切到 Pro 且结果为空通知 deliver 并带正 `wxId`
- **THEN** prediction MUST 在写回成功后通知 voice after-write
- **AND** MUST NOT 自行对用户扇出临近提醒

#### Scenario: 新增送达携带该条记录

- **WHEN** Go 在非预约 history 新增成功后通知 deliver
- **THEN** 请求 MUST 含该条 `historyId`、`eventId`、`eventNumber`、`startTime` 与 `endTime`
- **AND** prediction MUST 能仅凭该条完成增量学习，而不再为这一条去翻页拉 history
