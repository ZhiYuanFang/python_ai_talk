# Spec Delta

## MODIFIED Requirements

### Requirement: prediction 在线学习内部契约

Go 调用 prediction 学习或推理 MUST 携带 `deviceNo`，并 MUST 区分新增、改删/补记与只读推理。成功响应 MUST 含根级 `eventId` 与正 `nextAt`，`nextAt` MUST 为与 `startTime` 同格式、同量级的 unix 秒完整时刻。有子的根 MUST 另带胜出子 `leafEventId`，该 `nextAt` MUST 等于该子自己给出的预测时刻。`lastStart` 若出现 MUST 同为 unix 秒。infer 与 deliver 成功 MUST NOT 由 Python 写 Pro Redis。HTTP 失败时 Go MUST 视为重算失败；CUD 后失败时 Pro Redis MUST 保持空，MUST NOT 用基础轨回填。满门槛且完成当前版本重建后，若已发生非预约根仍能给出未来时刻，成功响应 MUST 含这些根的 unix 秒 `nextAt`，MUST NOT 因时刻头爆炸而对它们一律省略。CUD 成功 MUST NOT 要求 Python 先做逐条增量再返回。

#### Scenario: 新增通知走增量学习

- **WHEN** Go 通知某宝宝新建一条非预约并请求更新预测
- **THEN** 请求 MUST 能识别为新增
- **AND** 请求 MUST 含该条 `historyId`、`eventId`、用量或用时所需字段与起止时刻
- **AND** 成功响应 MUST 能解析出按根给出的 `nextAt` 列表
- **AND** 成功响应 MUST NOT 表示已启动后台重训

#### Scenario: 改删通知走重建

- **WHEN** Go 通知某宝宝修改或删除历史并请求更新预测
- **THEN** 请求 MUST 能识别为改删或补记
- **AND** MUST NOT 被当成仅新增一条的增量学习

#### Scenario: CUD 后推理失败保持空待办

- **WHEN** CUD 已清空 Pro imminent，随后 prediction 推理 HTTP 失败
- **THEN** Go MUST NOT 用基础轨列表写入 Pro 键

#### Scenario: 推理结束后不再回调重训完成

- **WHEN** prediction 完成一次成功的新增重建与推理
- **THEN** prediction MUST NOT 再向 voice 发送重训完成回调

#### Scenario: 成功响应不再给出加一分钟占位

- **WHEN** 该宝宝喂养或睡眠间隔多为数小时，且 infer 或 deliver 后的成功预测可读
- **THEN** 对应根的 `nextAt` MUST 明显晚于当前时刻之后 60 秒
- **AND** 胜出叶子 expect 若存在，MUST NOT 为个位数秒或个位数用量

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

#### Scenario: 成功 nextAt 与 startTime 同量级

- **WHEN** infer 或 deliver 成功且某非预约根带正 `nextAt` 与 `lastStart`
- **THEN** 二者 MUST 同为与历史 `startTime` 相同量级的 unix 秒
- **AND** MUST NOT 出现比 `lastStart` 多数个数量级的 `nextAt`

#### Scenario: 重建后成功响应重新带上机器学习时刻

- **WHEN** 该宝宝非预约不少于 30 条，当前版本模型已按秒级 ML 窗重建，且至少一根已发生非预约仍能给出未来时刻
- **THEN** infer 或 deliver 成功响应 MUST 含该根与 `startTime` 同量级的 unix 秒 `nextAt`
- **AND** MUST NOT 因时刻头爆炸返回空的非预约 `events` 列表

#### Scenario: 有子根带出胜出子

- **WHEN** 喂养根下配方奶的未来 `nextAt` 早于母乳，且 infer 或 deliver 成功
- **THEN** 成功响应 MUST 只含该喂养根一条机器学习结果
- **AND** 该条 MUST 含 `leafEventId` 指向配方奶
- **AND** 该条 `nextAt` MUST 等于配方奶自己给出的预测时刻

### Requirement: prediction deliver 内部契约

Go 调用 `POST /v1/internal/deliver` MUST 携带 `deviceNo` 与内部密钥。请求 MAY 含 `mutation`（create|update|delete|ensure|switch|none）、`createdNonAppointment` 与正 `wxId`。当 `mutation=create` 且本次为非预约新增时，请求 MUST 携带该条学习所需字段：`historyId`、`eventId`、`eventNumber`、`startTime`、`endTime`。无密钥 MUST 拒绝。成功时 prediction MUST 返回预测 JSON，MUST NOT 写 Pro Redis，MUST NOT PUBLISH `app:predict:pro:notify`。Go 写回成功后若带正 `wxId`，Go MUST 自行做 after-write 补发，MUST NOT 要求 prediction 写 Go 业务库。关/开推演后的取数 MUST 使用 `mutation=none`，MUST NOT 要求携带历史行字段。新增送达成功后，prediction MUST 已按当时 ML 窗重建，MUST NOT 只吸收这一条增量。

#### Scenario: 切轨送达带 wxId

- **WHEN** Go 因切到 Pro 且结果为空向 prediction 取数并带正 `wxId`
- **THEN** Go MUST 在写回成功后对该 wx 做进窗补发
- **AND** prediction MUST NOT 自行对用户扇出临近提醒

#### Scenario: 新增送达携带该条记录

- **WHEN** Go 在非预约 history 新增成功后通知 prediction 学习
- **THEN** 请求 MUST 含该条 `historyId`、`eventId`、`eventNumber`、`startTime` 与 `endTime`
- **AND** prediction MUST 能从当时 ML 窗读到该条并完成当次近窗重建，而不再为这一条去翻页拉 history

#### Scenario: 关推演送达为只读推理

- **WHEN** Go 在关闭根集合写入成功后向 prediction 取数
- **THEN** 请求 MUST 能识别为 `mutation=none`
- **AND** MUST NOT 要求携带 `historyId` 等新增学习字段

### Requirement: Go 写回 Pro 键内部契约

刷新快照、history CUD、关/开推演、ensure 与切到 Pro 需要更新 Pro 数字时，Go MUST 调用 prediction 取得 JSON，再裁定并写入 Pro Redis 键，MUST NOT 再要求 Python 写这些键。写入 pending、展示或叫醒的 `nextAt` MUST 为与当前 unix 秒同一量级。上一份展示中非 unix 秒量级的旧 `nextAt` MUST 立即作废，MUST NOT 套 1 小时留旧。成功写回后 Go MUST PUBLISH `app:predict:pro:notify`，载荷 MUST 为裁定后的展示 JSON。CUD 后写回失败时 Pro pending MUST 保持空，MUST NOT 用基础轨回填。关闭集合读取失败 MUST NOT 单独构成写回失败。写回 MUST 按根保存 Python 给出的 `nextAt`、可选 `leafEventId` 与 expect，MUST NOT 因目录 `mergePredict=true` 剥掉 expect。

#### Scenario: 刷新后由 Go PUBLISH

- **WHEN** 已选用 Pro 的快照刷新触发异步重算且裁定成功
- **THEN** Go MUST 写回展示键
- **AND** MUST PUBLISH 裁定后的展示
- **AND** Python MUST NOT 为此次重算写 Pro 键

#### Scenario: CUD 失败不回填基础轨

- **WHEN** CUD 已清空 Pro imminent，随后 prediction HTTP 失败或 Go 写回失败
- **THEN** Go MUST NOT 用基础轨列表写入 Pro 键

#### Scenario: 关闭集合读失败仍写回

- **WHEN** CUD 已清空 Pro imminent，随后 Python 返回可用 JSON，但关闭集合 Redis 读取失败
- **THEN** Go MUST 按全部根推演开启继续写回 pending 与展示
- **AND** MUST NOT 仅因该次读取失败让 Pro pending 保持空

#### Scenario: 写回不保留非 unix 秒旧猜

- **WHEN** 上一份展示某机器学习根 `nextAt` 不是与当前时刻同一量级的 unix 秒，随后写回成功
- **THEN** 新展示与 pending MUST NOT 再含该非 unix 秒 `nextAt`
- **AND** MUST NOT 仅因 `now - 旧 nextAt` 仍小于等于 3600 而留下该旧值

#### Scenario: 原先合并根写回仍保留 expect

- **WHEN** 喂养根目录标记为合并预测，Python 给出该根正 `nextAt`、胜出子与正 expect，随后写回成功
- **THEN** 展示与 pending MUST 仍含该 expect
- **AND** MUST 仍能读出胜出子 `leafEventId`
