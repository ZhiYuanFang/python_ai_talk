# Spec Delta

## MODIFIED Requirements

### Requirement: prediction 在线学习内部契约

Go 调用 prediction 学习或推理 MUST 携带 `deviceNo`，并 MUST 区分新增、改删/补记与只读推理。成功响应 MUST 含事件 `eventId` 与正 `nextAt`，`nextAt` MUST 为与 `startTime` 同格式、同量级的 unix 秒完整时刻，且 MUST 晚于该叶 `lastStart`。有子时每个已发生叶子 MUST 各一条。`nextAt` MAY 早于当前墙钟。`lastStart` 若出现 MUST 同为 unix 秒。infer 与 deliver 成功 MUST NOT 由 Python 写 Pro Redis。HTTP 失败时 Go MUST 视为重算失败；CUD 后失败时 Pro Redis MUST 保持空，MUST NOT 用基础轨回填。满门槛且完成当前版本重建后，若已发生非预约叶仍能给出晚于其 `lastStart` 的时刻，成功响应 MUST 含这些叶的 unix 秒 `nextAt`，MUST NOT 因时刻头爆炸而对它们一律省略。CUD 成功 MUST NOT 要求 Python 先做逐条增量再返回。

#### Scenario: 新增通知走增量学习

- **WHEN** Go 通知某宝宝新建一条非预约并请求更新预测
- **THEN** 请求 MUST 能识别为新增
- **AND** 请求 MUST 含该条 `historyId`、`eventId`、用量或用时所需字段与起止时刻
- **AND** 成功响应 MUST 能解析出按叶给出的 `nextAt` 列表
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
- **THEN** 对应叶的 `nextAt` MUST 明显晚于该叶 `lastStart` 之后 60 秒
- **AND** 该叶 expect 若存在，MUST NOT 为个位数秒或个位数用量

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

- **WHEN** infer 或 deliver 成功且某非预约叶带正 `nextAt` 与 `lastStart`
- **THEN** 二者 MUST 同为与历史 `startTime` 相同量级的 unix 秒
- **AND** MUST NOT 出现比 `lastStart` 多数个数量级的 `nextAt`
- **AND** `nextAt` MUST 晚于该叶 `lastStart`

#### Scenario: 过点 nextAt 仍可出现在成功响应

- **WHEN** 某叶按上次开始算出的 `nextAt` 已早于当前墙钟，且该叶尚未再次记下，随后 infer 或 deliver 成功
- **THEN** 成功响应 MUST 仍含该叶这一个 unix 秒 `nextAt`
- **AND** MUST NOT 仅因该点已过墙钟而省略该叶或改成更晚点

#### Scenario: 重建后成功响应重新带上机器学习时刻

- **WHEN** 该宝宝非预约不少于 30 条，当前版本模型已按秒级 ML 窗重建，且至少一叶已发生非预约仍能给出晚于其 `lastStart` 的时刻
- **THEN** infer 或 deliver 成功响应 MUST 含该叶与 `startTime` 同量级的 unix 秒 `nextAt`
- **AND** MUST NOT 因时刻头爆炸返回空的非预约 `events` 列表

#### Scenario: 有子根带出胜出子

- **WHEN** 喂养根下配方奶的 `nextAt` 早于母乳，且 infer 或 deliver 成功
- **THEN** 成功响应 MUST 同时含配方奶与母乳
- **AND** 配方奶条 MUST 含 `leafEventId` 指向配方奶
- **AND** 该条 `nextAt` MUST 等于配方奶自己给出的预测时刻

### Requirement: Go 写回 Pro 键内部契约

刷新快照、history CUD、关/开推演、ensure 与切到 Pro 需要更新 Pro 数字时，Go MUST 调用 prediction 取得 JSON，再按叶写入 Pro Redis 键，MUST NOT 再要求 Python 写这些键。写入 pending、展示或叫醒的 `nextAt` MUST 为 unix 秒，且 MUST 晚于该叶 `lastStart`。`nextAt` MAY 早于当前墙钟。非 unix 秒旧猜 MUST 立即作废。`lastStart` 回退时 MUST 写入本次 `nextAt` 与 expect。成功写回后 Go MUST PUBLISH `app:predict:pro:notify`。CUD 后写回失败时 Pro pending MUST 保持空，MUST NOT 用基础轨回填。关闭集合读取失败 MUST NOT 单独构成写回失败。写回 MUST 保存 Python 给出的 `nextAt`、可选 `leafEventId` 与 expect。系统 MUST NOT 再套 1 小时留旧，MUST NOT 写入漏记点。

#### Scenario: 刷新后由 Go PUBLISH

- **WHEN** 已选用 Pro 的快照刷新触发异步重算且写回成功
- **THEN** Go MUST 写回展示键
- **AND** MUST PUBLISH 写回后的展示
- **AND** Python MUST NOT 为此次重算写 Pro 键

#### Scenario: CUD 失败不回填基础轨

- **WHEN** CUD 已清空 Pro imminent，随后 prediction HTTP 失败或 Go 写回失败
- **THEN** Go MUST NOT 用基础轨列表写入 Pro 键

#### Scenario: 关闭集合读失败仍写回

- **WHEN** CUD 已清空 Pro imminent，随后 Python 返回可用 JSON，但关闭集合 Redis 读取失败
- **THEN** Go MUST 按全部根推演开启继续写回 pending 与展示
- **AND** MUST NOT 仅因该次读取失败让 Pro pending 保持空

#### Scenario: 写回不保留非 unix 秒旧猜

- **WHEN** 上一份展示某机器学习叶 `nextAt` 不是与当前时刻同一量级的 unix 秒，随后写回成功
- **THEN** 新展示与 pending MUST NOT 再含该非 unix 秒 `nextAt`

#### Scenario: 原先合并根写回仍保留 expect

- **WHEN** 喂养根目录标记为合并预测，Python 给出该叶正 `nextAt` 与正 expect，随后写回成功
- **THEN** 展示与 pending MUST 仍含该 expect
- **AND** MUST 仍能读出 `leafEventId`

#### Scenario: 过点 nextAt 仍写入 pending 与展示

- **WHEN** Python 某叶给出已早于当前墙钟、但仍晚于该叶 `lastStart` 的 unix 秒 `nextAt`，随后写回成功
- **THEN** 展示与 pending MUST 仍含该 `nextAt`
- **AND** MUST NOT 仅因过点省略该叶或改写成更晚点

#### Scenario: lastStart 回退不留旧猜

- **WHEN** CUD 写回时某叶本次 `lastStart` 小于展示旧 `lastStart`，Python 给出晚于新 `lastStart` 的正 `nextAt`
- **THEN** 展示与 pending MUST 使用本次 `nextAt` 与 expect
- **AND** MUST NOT 继续留下回退前的旧猜

### Requirement: 展示事件可带漏记点契约

Go 写回的 Pro 展示 `events` 项 MUST NOT 再带非空 `missedTips`。无漏记时 MUST 省略该字段或给空数组。pending 叫醒项 MUST NOT 携带 `missedTips`。写回 MUST 清掉上一份展示里残留的漏记点。

#### Scenario: 换猜后展示带最近漏记点

- **WHEN** 某叶旧猜已过点且该叶尚未再次记下，随后写回成功
- **THEN** 该展示事件 MUST NOT 含非空 `missedTips`
- **AND** pending MUST NOT 要求携带漏记点

#### Scenario: 残留漏记点在下次写回清空

- **WHEN** 上一份展示某叶仍留有旧 `missedTips`，随后任意一次 Pro 写回成功
- **THEN** 新展示该叶 MUST NOT 再含这些漏记点
