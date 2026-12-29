# Spec Delta

## ADDED Requirements

### Requirement: Go 写回 Pro 键内部契约

刷新快照、history CUD、关/开推演、ensure 与切到 Pro 需要更新 Pro 数字时，Go MUST 调用 prediction 取得 JSON，再裁定并写入 Pro Redis 键，MUST NOT 再要求 Python 写这些键。成功写回后 Go MUST PUBLISH `app:predict:pro:notify`，载荷 MUST 为裁定后的展示 JSON。CUD 后写回失败时 Pro pending MUST 保持空，MUST NOT 用基础轨回填。

#### Scenario: 刷新后由 Go PUBLISH

- **WHEN** 已选用 Pro 的快照刷新触发异步重算且裁定成功
- **THEN** Go MUST 写回展示键
- **AND** MUST PUBLISH 裁定后的展示
- **AND** Python MUST NOT 为此次重算写 Pro 键

#### Scenario: CUD 失败不回填基础轨

- **WHEN** CUD 已清空 Pro imminent，随后 prediction HTTP 失败或 Go 写回失败
- **THEN** Go MUST NOT 用基础轨列表写入 Pro 键

### Requirement: 展示事件可带漏记点契约

Go 写回的 Pro 展示 `events` 项 MAY 含 `missedTips`，值为 unix 秒数组，最多 3 个，按时间升序。无漏记时 MUST 省略或给空数组。pending 叫醒项 MUST NOT 要求携带 `missedTips`。

#### Scenario: 换猜后展示带最近漏记点

- **WHEN** 某桶旧猜因超过 1 小时被新 `nextAt` 替换并写回展示
- **THEN** 该展示事件 MUST 能读到被替换的旧猜秒值
- **AND** `missedTips` MUST NOT 超过 3 个

## MODIFIED Requirements

### Requirement: prediction 在线学习内部契约

Go 调用 prediction 学习或推理 MUST 携带 `deviceNo`，并 MUST 区分新增、改删/补记与只读推理。成功响应 MUST 含桶级 `eventId` 与正 `nextAt`，`nextAt` MUST 为与 `startTime` 同格式的 unix 秒完整时刻。infer 与 deliver 成功 MUST NOT 由 Python 写 Pro Redis。HTTP 失败时 Go MUST 视为重算失败；CUD 后失败时 Pro Redis MUST 保持空，MUST NOT 用基础轨回填。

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
- **THEN** 对应事件的 `nextAt` MUST 明显晚于当前时刻之后 60 秒
- **AND** 非合并 expect 若存在，MUST NOT 为个位数秒或个位数用量

#### Scenario: 成功 alerts 不含 overdue

- **WHEN** infer 或 deliver 成功且返回 `alerts`
- **THEN** 列表中 MUST NOT 出现 `code=overdue`

#### Scenario: 成功响应不写 Pro 键

- **WHEN** infer 或 deliver 学习推理成功
- **THEN** 响应 MUST 能解析出直接给出的 unix 秒 `nextAt`
- **AND** Python MUST NOT 因该次成功改写 Pro Redis

#### Scenario: 关推演取数为只读

- **WHEN** Go 因关推演向 prediction 取数
- **THEN** 请求 MUST 使用 `mutation=none`
- **AND** MUST NOT 把旧权重视为已吸收新的历史记录

### Requirement: prediction deliver 内部契约

Go 调用 `POST /v1/internal/deliver` MUST 携带 `deviceNo` 与内部密钥。请求 MAY 含 `mutation`（create|update|delete|ensure|switch|none）、`createdNonAppointment` 与正 `wxId`。当 `mutation=create` 且本次为非预约新增时，请求 MUST 携带该条学习所需字段：`historyId`、`eventId`、`eventNumber`、`startTime`、`endTime`。无密钥 MUST 拒绝。成功时 prediction MUST 返回预测 JSON，MUST NOT 写 Pro Redis，MUST NOT PUBLISH `app:predict:pro:notify`。Go 写回成功后若带正 `wxId`，Go MUST 自行做 after-write 补发，MUST NOT 要求 prediction 写 Go 业务库。关/开推演后的取数 MUST 使用 `mutation=none`，MUST NOT 要求携带历史行字段。

#### Scenario: 切轨送达带 wxId

- **WHEN** Go 因切到 Pro 且结果为空向 prediction 取数并带正 `wxId`
- **THEN** Go MUST 在写回成功后对该 wx 做进窗补发
- **AND** prediction MUST NOT 自行对用户扇出临近提醒

#### Scenario: 新增送达携带该条记录

- **WHEN** Go 在非预约 history 新增成功后通知 prediction 学习
- **THEN** 请求 MUST 含该条 `historyId`、`eventId`、`eventNumber`、`startTime` 与 `endTime`
- **AND** prediction MUST 能仅凭该条完成增量学习，而不再为这一条去翻页拉 history

#### Scenario: 关推演送达为只读推理

- **WHEN** Go 在关闭根集合写入成功后向 prediction 取数
- **THEN** 请求 MUST 能识别为 `mutation=none`
- **AND** MUST NOT 要求携带 `historyId` 等新增学习字段

### Requirement: 预测推演关闭根 SHALL 按宝宝上报并持久化

已登录客户端 MUST 能按 `deviceNo` 上报当前关闭推演的根 `eventId` 全量集合。Go MUST 按宝宝覆盖写入该集合，MUST NOT 按 `wxId` 分存。空列表 MUST 表示全部根推演开启。上报成功且该宝宝仍有有效 Pro 绑定时，Go MUST 异步向 prediction 取数且 `mutation=none`，再按关闭集合过滤并写回 Pro 键，MUST NOT 等待该重算完成才返回上报 HTTP。未登录 MUST 拒绝。

#### Scenario: 关闭根上报后触发 Pro 重写

- **WHEN** 已登录用户关闭某根推演并成功上报该宝宝关闭集合
- **THEN** Go MUST 持久化该集合
- **AND** MUST 异步取数并写回，且不得把这次当成新增学习

#### Scenario: 空集合表示全部开启

- **WHEN** 客户端上报关闭集合为空
- **THEN** Go MUST 将该宝宝视为无关闭根
- **AND** 随后写键 MUST NOT 仅因关闭集合丢掉已算出的开启桶

## REMOVED Requirements

### Requirement: deliver 写 Pro 键 SHALL 读取关闭根集合

**Reason**: 写 Pro 键改由 Go 执行，关闭集合改由 Go 在写回前读取。
**Migration**: Go 写回前读取 `voice:predict:forecastoff:{deviceNo}` 并过滤 pending、展示与 alerts。
