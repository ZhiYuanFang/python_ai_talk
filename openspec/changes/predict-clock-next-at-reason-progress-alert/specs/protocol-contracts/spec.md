# Spec Delta

## ADDED Requirements

### Requirement: prediction 钟点原因与进度告警内部契约

infer 与 deliver 成功时，每条带正 `nextAt` 的非预约叶 MUST 含原因对象。原因 MUST 含本来预计时刻、当前 `nextAt`，有 expect 时 MUST 含对应本来预计与当前用量或用时。其它事件 MUST 最多 3 条，每条 MUST 含该记录身份与开始时刻。原因 MUST NOT 要求携带中位间隔或 `nextAt` 减 `lastStart`。非预约 CUD 成功时，响应 `alerts` MUST 为本次进度判断结果；每条 MUST 含 `level`、`eventId`、`code`、`message`，且 `message` MUST 含本次判断所依据的时刻。非 CUD 的 infer 或 deliver MUST NOT 被要求重算进度告警。Python MUST NOT 因返回原因或告警而写 Pro Redis。

#### Scenario: 成功叶子可解析钟点原因

- **WHEN** infer 或 deliver 成功且某非预约叶带正 `nextAt`
- **THEN** 该条 MUST 能解析出本来预计时刻与当前 `nextAt`
- **AND** 其它事件若存在 MUST 不超过 3 条
- **AND** MUST NOT 要求原因含中位间隔

#### Scenario: CUD 成功可解析带判断时刻的告警

- **WHEN** 非预约 CUD 后 deliver 成功且返回 `alerts`
- **THEN** 每条告警 MUST 能解析出 `eventId`、`code` 与 `message`
- **AND** `message` MUST 含本次判断所依据的时刻
- **AND** 列表 MUST NOT 含 `code=long_gap`、`code=short_gap` 或 `code=overdue`

### Requirement: Go 展示与 Hub 总览钟点原因及 CUD 告警契约

Go 写回 Pro 展示时，MUST 把 Python 给出的叶子原因写入展示 `events`。非预约 CUD 写回 MUST 用本次 Python `alerts` 覆盖展示告警。快照刷新、关推演、ensure 与切轨写回 MUST 保留上一份展示告警，MUST NOT 仅因墙钟变化重算。Hub 设备预测总览 MUST 返回这些展示原因与告警。pending 叫醒项 MUST NOT 要求携带原因或告警判断时刻。旧客户端忽略新字段时，原有 `nextAt` 与 expect 读取 MUST 仍可用。

#### Scenario: CUD 写回后展示含新告警

- **WHEN** 非预约 CUD 后 Python 给出进度告警，随后 Pro 写回成功
- **THEN** 展示 `alerts` MUST 含这些告警
- **AND** 对应 `message` MUST 含判断时刻

#### Scenario: 刷新写回保留上一份告警

- **WHEN** 已选用 Pro 的快照刷新写回成功，且本次不是非预约 CUD
- **THEN** 展示 `alerts` MUST 仍为写回前的上一份告警
- **AND** MUST NOT 要求 Hub 为该次只读总览重新推理

## MODIFIED Requirements

### Requirement: prediction 在线学习内部契约

Go 调用 prediction 学习或推理 MUST 携带 `deviceNo`，并 MUST 区分新增、改删/补记与只读推理。成功响应 MUST 含叶子级 unix 秒 `nextAt`，且 MUST 等于时刻头直接给出的完整时刻。有子时每个能给出正时刻的叶子 MUST 各一条并带 `rootEventId`。Python MUST NOT 写 Pro Redis。CUD 失败时 Pro Redis MUST 保持空，MUST NOT 用基础轨回填。成功响应 MUST NOT 再用 `medianSec` 解释 `nextAt` 或生成告警。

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

- **WHEN** 该宝宝喂养或睡眠相邻发生多为数小时，且 infer 或 deliver 后的成功预测可读
- **THEN** 对应叶的 `nextAt` MUST 明显晚于该叶 `lastStart` 之后 60 秒
- **AND** 叶子 expect 若存在，MUST NOT 为个位数秒或个位数用量

#### Scenario: 成功 alerts 不含 overdue

- **WHEN** infer 或 deliver 成功且返回 `alerts`
- **THEN** 列表中 MUST NOT 出现 `code=overdue`
- **AND** MUST NOT 出现 `code=long_gap` 或 `code=short_gap`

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

#### Scenario: 重建后成功响应重新带上机器学习时刻

- **WHEN** 该宝宝非预约不少于 30 条，当前版本模型已按秒级 ML 窗重建，且至少一叶已发生非预约仍能给出晚于其 `lastStart` 的时刻
- **THEN** infer 或 deliver 成功响应 MUST 含该叶与 `startTime` 同量级的 unix 秒 `nextAt`
- **AND** MUST NOT 因时刻头爆炸返回空的非预约 `events` 列表

#### Scenario: 有子根带出胜出子

- **WHEN** 喂养根下配方奶与母乳都能给出晚于各自 `lastStart` 的时刻，且 infer 或 deliver 成功
- **THEN** 成功响应 MUST 分别含配方奶与母乳的叶子结果
- **AND** 每条 MUST 含对应 `rootEventId`
- **AND** MUST NOT 再把有子根收成只含一个胜出子的一条

### Requirement: Go 写回 Pro 键内部契约

刷新快照、history CUD、关/开推演、ensure 与切到 Pro 需要更新 Pro 数字时，Go MUST 调用 prediction 取得 JSON 并写入 Pro Redis 键。写入的 `nextAt` MUST 为 unix 秒。非 unix 秒旧猜 MUST 立即作废。成功写回后 Go MUST PUBLISH 裁定后的展示。CUD 失败时 MUST NOT 用基础轨回填。写回 MUST 按叶保存 `nextAt` 与 expect。非预约 CUD 写回 MUST 保存本次 Python 进度告警。非 CUD 写回 MUST 保留上一份展示告警。

#### Scenario: 刷新后由 Go PUBLISH

- **WHEN** 已选用 Pro 的快照刷新触发异步重算且裁定成功
- **THEN** Go MUST 写回展示键
- **AND** MUST PUBLISH 裁定后的展示
- **AND** Python MUST NOT 为此次重算写 Pro 键
- **AND** 展示 `alerts` MUST 仍为刷新前的上一份告警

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
- **AND** MUST NOT 仅因 `now - 旧 nextAt` 仍小于等于 3600 而留下该旧值

#### Scenario: 原先合并根写回仍保留 expect

- **WHEN** 喂养根目录标记为合并预测，Python 给出该根下叶子正 `nextAt` 与正 expect，随后写回成功
- **THEN** 展示与 pending MUST 仍含该 expect
- **AND** MUST 仍能读出该叶 `leafEventId`
