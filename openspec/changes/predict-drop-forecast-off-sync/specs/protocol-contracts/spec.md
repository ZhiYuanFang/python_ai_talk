# Spec Delta

## ADDED Requirements

### Requirement: 关闭推演集合上报契约 SHALL 废止

系统 MUST NOT 再要求已登录客户端上报关闭推演根集合。Go MUST NOT 再暴露 `PUT /device/api/predict/forecast-off`。写回 MUST NOT 再读取或写入 `voice:predict:forecastoff:{deviceNo}`。旧客户端若仍调用该上报，MUST NOT 再改变 Pro pending 或展示。

#### Scenario: 上报接口不再改 pending

- **WHEN** 客户端仍向关闭推演上报路径提交根 `eventId` 列表
- **THEN** 系统 MUST NOT 因此改写 Pro pending
- **AND** MUST NOT 再按该列表过滤已算出的叶

#### Scenario: 写回不依赖关闭集合键

- **WHEN** Pro 写回成功，且 Redis 仍留有旧关闭推演集合
- **THEN** pending MUST 仍按本次 Python 给出的叶写入
- **AND** MUST NOT 仅因旧键存在而丢掉这些叶

## MODIFIED Requirements

### Requirement: prediction deliver 内部契约

Go 调用 `POST /v1/internal/deliver` MUST 携带 `deviceNo` 与内部密钥。请求 MAY 含 `mutation`（create|update|delete|ensure|switch|none）、`createdNonAppointment` 与正 `wxId`。当 `mutation=create` 且本次为非预约新增时，请求 MUST 携带该条学习所需字段：`historyId`、`eventId`、`eventNumber`、`startTime`、`endTime`。无密钥 MUST 拒绝。成功时 prediction MUST 返回预测 JSON，MUST NOT 写 Pro Redis，MUST NOT PUBLISH `app:predict:pro:notify`。Go 写回成功后若带正 `wxId`，Go MUST 自行 after-write 补发。关/开本机推演 MUST NOT 再触发 deliver。新增送达成功后，prediction MUST 已按当时 ML 窗重建，MUST NOT 只吸收这一条增量。

#### Scenario: 切轨送达带 wxId

- **WHEN** Go 因切到 Pro 且结果为空向 prediction 取数并带正 `wxId`
- **THEN** Go MUST 在写回成功后对该 wx 做进窗补发
- **AND** prediction MUST NOT 自行对用户扇出临近提醒

#### Scenario: 新增送达携带该条记录

- **WHEN** Go 在非预约 history 新增成功后通知 prediction 学习
- **THEN** 请求 MUST 含该条 `historyId`、`eventId`、`eventNumber`、`startTime` 与 `endTime`
- **AND** prediction MUST 能从当时 ML 窗读到该条并完成当次近窗重建，而不再为这一条去翻页拉 history

#### Scenario: 关推演送达为只读推理

- **WHEN** 用户仅在本机关闭或打开某根推演
- **THEN** Go MUST NOT 因此调用 deliver
- **AND** MUST NOT 把这次开关变更当成新增学习

### Requirement: Go 写回 Pro 键内部契约

刷新快照、history CUD、ensure 与切到 Pro 需要更新 Pro 数字时，Go MUST 调用 prediction 取得 JSON，再裁定并写入 Pro Redis 键，MUST NOT 再要求 Python 写这些键。写入 pending、展示或叫醒的 `nextAt` MUST 为与当前 unix 秒同一量级。上一份展示中非 unix 秒量级的旧 `nextAt` MUST 立即作废，MUST NOT 套 1 小时留旧。成功写回后 Go MUST PUBLISH `app:predict:pro:notify`，载荷 MUST 为裁定后的展示 JSON。CUD 后写回失败时 Pro pending MUST 保持空，MUST NOT 用基础轨回填。写回 MUST NOT 再读取关闭推演集合，MUST NOT 仅因旧关闭集合丢掉 Python 已给出的叶。写回 MUST 按根保存 Python 给出的 `nextAt`、可选 `leafEventId` 与 expect，MUST NOT 因目录 `mergePredict=true` 剥掉 expect。

#### Scenario: 刷新后由 Go PUBLISH

- **WHEN** 已选用 Pro 的快照刷新触发异步重算且裁定成功
- **THEN** Go MUST 写回展示键
- **AND** MUST PUBLISH 裁定后的展示
- **AND** Python MUST NOT 为此次重算写 Pro 键

#### Scenario: CUD 失败不回填基础轨

- **WHEN** CUD 已清空 Pro imminent，随后 prediction HTTP 失败或 Go 写回失败
- **THEN** Go MUST NOT 用基础轨列表写入 Pro 键

#### Scenario: 关闭集合读失败仍写回

- **WHEN** CUD 已清空 Pro imminent，随后 Python 返回可用 JSON，且 Redis 仍留有旧关闭推演集合
- **THEN** Go MUST 按本次 Python 给出的叶继续写回 pending 与展示
- **AND** MUST NOT 仅因旧关闭集合让这些叶从 pending 消失

#### Scenario: 写回不保留非 unix 秒旧猜

- **WHEN** 上一份展示某机器学习根 `nextAt` 不是与当前时刻同一量级的 unix 秒，随后写回成功
- **THEN** 新展示与 pending MUST NOT 再含该非 unix 秒 `nextAt`
- **AND** MUST NOT 仅因 `now - 旧 nextAt` 仍小于等于 3600 而留下该旧值

#### Scenario: 原先合并根写回仍保留 expect

- **WHEN** 喂养根目录标记为合并预测，Python 给出该根正 `nextAt`、胜出子与正 expect，随后写回成功
- **THEN** 展示与 pending MUST 仍含该 expect
- **AND** MUST 仍能读出胜出子 `leafEventId`

## REMOVED Requirements

### Requirement: 预测推演关闭根 SHALL 按宝宝上报并持久化

**Reason**: 关推演不再同步到服务端，关闭集合不再持久化，也不再触发 Pro 写回。
**Migration**: 客户端停止调用 `PUT /device/api/predict/forecast-off`。本机开关继续本地持久化。服务端 pending 改跟 Python 本次结果，不再按关闭集合过滤。
