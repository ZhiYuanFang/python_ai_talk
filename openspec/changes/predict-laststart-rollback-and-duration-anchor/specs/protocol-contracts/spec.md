# Spec Delta

## ADDED Requirements

### Requirement: 下一次用时契约 SHALL 按预测开始时刻给出

infer 与 deliver 成功且某叶带 duration expect 时，`expectDurationSec` MUST 按该叶本次 `nextAt` 的开始时段估计。系统 MUST NOT 仅因请求发生在白天，就把惯常夜睡开始时段的下一次睡眠用时给成白天小睡量级。`lastStart` 若出现 MUST 仍为 unix 秒，并 MUST 反映当次窗口里该叶最近一次真实开始时刻。

#### Scenario: 删除补记后 lastStart 回到仍存在的最近一次

- **WHEN** 某叶刚被补记的最近一次发生已被删除，随后 infer 或 deliver 成功
- **THEN** 该叶 `lastStart` MUST 等于删除后窗口里仍存在的最近一次开始时刻
- **AND** MUST NOT 继续返回已删记录的开始时刻

#### Scenario: 夜睡 nextAt 的用时不按白天钟点给出

- **WHEN** 当前为下午，睡眠成功响应带晚上的未来 `nextAt` 与正 `expectDurationSec`，且该宝宝夜里长睡多为十余小时
- **THEN** 该 `expectDurationSec` MUST 与夜里长睡同一量级
- **AND** MUST NOT 给出白天小睡量级秒数

## MODIFIED Requirements

### Requirement: prediction 在线学习内部契约

Go 调用 prediction 学习或推理 MUST 携带 `deviceNo`，并 MUST 区分新增、改删/补记、手动刷新重训与只读推理。成功响应 MUST 含根级 `eventId` 与正 `nextAt`，`nextAt` MUST 为与 `startTime` 同格式、同量级的 unix 秒完整时刻。有子的根 MUST 另带胜出子 `leafEventId`，该 `nextAt` MUST 等于该子自己给出的预测时刻。`lastStart` 若出现 MUST 同为 unix 秒，并 MUST 为当次窗口中该叶最近一次真实开始时刻。下一次 duration expect 若出现，MUST 按该叶本次 `nextAt` 估计。infer 与 deliver 成功 MUST NOT 由 Python 写 Pro Redis。HTTP 失败时 Go MUST 视为重算失败；CUD 后失败时 Pro Redis MUST 保持空，MUST NOT 用基础轨回填。满门槛且当前版本模型可用后，若已发生非预约根仍能给出未来时刻，成功响应 MUST 含这些根的 unix 秒 `nextAt`，MUST NOT 因时刻头爆炸而对它们一律省略。CUD 成功 MUST NOT 要求 Python 先做逐条增量或当次整模重建再返回。满 24 小时触发的异步重训，成功响应 MAY 表示已启动后台重训。

#### Scenario: 新增通知走增量学习

- **WHEN** Go 通知某宝宝新建一条非预约并请求更新预测
- **THEN** 请求 MUST 能识别为新增
- **AND** 请求 MUST 含该条 `historyId`、`eventId`、用量或用时所需字段与起止时刻
- **AND** 成功响应 MUST 能解析出按根给出的 `nextAt` 列表
- **AND** 未满 24 小时时成功响应 MUST NOT 表示已启动后台重训

#### Scenario: 改删通知走重建

- **WHEN** Go 通知某宝宝修改或删除历史并请求更新预测
- **THEN** 请求 MUST 能识别为改删或补记
- **AND** MUST NOT 被当成仅新增一条的增量学习
- **AND** 当前模型可用且维数一致时，MUST NOT 要求该次请求内整模重建完成才返回

#### Scenario: CUD 后推理失败保持空待办

- **WHEN** CUD 已清空 Pro imminent，随后 prediction 推理 HTTP 失败
- **THEN** Go MUST NOT 用基础轨列表写入 Pro 键

#### Scenario: 推理结束后不再回调重训完成

- **WHEN** prediction 完成一次未满 24 小时的新增推理，且没有启动异步重训
- **THEN** prediction MUST NOT 向 voice 发送重训完成回调

#### Scenario: 满 24 小时新增可启动后台重训

- **WHEN** 已有当前版本模型且维数一致，距上次成功训练已满 24 小时，随后新增非预约并成功返回
- **THEN** 成功响应 MAY 表示已启动后台重训
- **AND** 重训成功后 MUST 再回调 voice 做二次写回

#### Scenario: 成功响应不再给出加一分钟占位

- **WHEN** 该宝宝喂养或睡眠间隔多为数小时，且 infer 或 deliver 后的成功预测可读
- **THEN** 对应根或叶子的 `nextAt` MUST 明显晚于当前时刻之后 60 秒
- **AND** 该条 expect 若存在，MUST NOT 为个位数秒或个位数用量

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
- **AND** MUST NOT 仅因这次开关变更重训

#### Scenario: 成功 nextAt 与 startTime 同量级

- **WHEN** infer 或 deliver 成功且某非预约结果带正 `nextAt` 与 `lastStart`
- **THEN** 二者 MUST 同为与历史 `startTime` 相同量级的 unix 秒
- **AND** MUST NOT 出现比 `lastStart` 多数个数量级的 `nextAt`
- **AND** `lastStart` MUST 对应当次窗口中该叶最近一次真实开始时刻

#### Scenario: 重建后成功响应重新带上机器学习时刻

- **WHEN** 该宝宝非预约不少于 30 条，当前版本模型可用，且至少一根已发生非预约仍能给出未来时刻
- **THEN** infer 或 deliver 成功响应 MUST 含该根与 `startTime` 同量级的 unix 秒 `nextAt`
- **AND** MUST NOT 因时刻头爆炸返回空的非预约 `events` 列表

#### Scenario: 有子根带出胜出子

- **WHEN** 喂养根下配方奶的未来 `nextAt` 早于母乳，且 infer 或 deliver 成功
- **THEN** 成功响应 MUST 只含该喂养根一条机器学习结果
- **AND** 该条 MUST 含 `leafEventId` 指向配方奶
- **AND** 该条 `nextAt` MUST 等于配方奶自己给出的预测时刻

### Requirement: Go 写回 Pro 键内部契约

刷新快照、history CUD、关/开推演、ensure、切到 Pro 以及重训完成二次写回需要更新 Pro 数字时，Go MUST 调用 prediction 取得 JSON，再裁定并写入 Pro Redis 键，MUST NOT 再要求 Python 写这些键。写入 pending、展示或叫醒的 `nextAt` MUST 为与当前 unix 秒同一量级。上一份展示中非 unix 秒量级的旧 `nextAt` MUST 立即作废，MUST NOT 套 1 小时留旧。某叶本次 `lastStart` 小于上一份展示中该叶 `lastStart` 时，Go MUST 立即作废旧猜并写入本次未来 `nextAt` 与 expect，MUST NOT 套 1 小时留旧，MUST NOT 把旧猜写入漏记点。成功写回后 Go MUST PUBLISH `app:predict:pro:notify`，载荷 MUST 为裁定后的展示 JSON。CUD 后写回失败时 Pro pending MUST 保持空，MUST NOT 用基础轨回填。关闭集合读取失败 MUST NOT 单独构成写回失败。写回 MUST 按根保存 Python 给出的 `nextAt`、可选 `leafEventId` 与 expect，MUST NOT 因目录 `mergePredict=true` 剥掉 expect。手动刷新重训后的写回与重训完成二次写回 MUST 允许突破 1 小时留旧。

#### Scenario: 刷新后由 Go PUBLISH

- **WHEN** 已选用 Pro 的快照刷新触发异步重训、推理且裁定成功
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

#### Scenario: 二次写回可换未满小时的旧猜

- **WHEN** 重训完成二次写回成功，某机器学习条目旧 `nextAt` 仍未超过 1 小时且没有新的真实发生，Python 给出未来正 `nextAt`
- **THEN** 写回 MUST 使用 Python 本次 `nextAt`
- **AND** MUST NOT 仅因未满 1 小时留下重训前旧猜

#### Scenario: lastStart 回退不留旧猜

- **WHEN** CUD 写回时某叶本次 `lastStart` 小于展示旧 `lastStart`，旧 `nextAt` 仍在未来，Python 给出未来正 `nextAt`
- **THEN** 展示与 pending MUST 使用本次 `nextAt` 与 expect
- **AND** MUST NOT 仅因 `now - 旧 nextAt` 仍小于等于 3600 留下旧猜
- **AND** MUST NOT 把该旧猜写入展示漏记点
