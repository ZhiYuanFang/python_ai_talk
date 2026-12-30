# Spec Delta

## ADDED Requirements

### Requirement: 机器学习时刻 SHALL 归一为 unix 秒

`python-prediction` 用于学习、推理与进行中 ETA 的历史 `startTime`/`endTime`，以及 deliver 新增载荷中的起止时刻，MUST 先归一为与历史 `startTime` 相同的 unix 秒。大于毫秒门槛的值 MUST 按毫秒折秒。归一后仍不是 unix 秒量级的时刻 MUST NOT 进入学习标签或间隔。系统 MUST NOT 把未归一的毫秒或更大数量级时刻直接当作 unix 秒去减出间隔。

#### Scenario: 毫秒时刻按秒学习

- **WHEN** ML 窗或新增载荷里某条 `startTime` 为毫秒量级，且折秒后与当前 unix 秒同量级
- **THEN** 该条 MUST 按折秒后的 unix 秒参与特征与标签
- **AND** MUST NOT 用未折秒的毫秒值计算该桶间隔

#### Scenario: 无法归一的时刻不进标签

- **WHEN** 某条起止时刻归一后仍不是 unix 秒量级
- **THEN** 该条 MUST NOT 作为时刻头或间隔样本
- **AND** MUST NOT 因此把整次推理标成已经给出合法 `nextAt`

### Requirement: 出口时间点 SHALL 与 lastStart 同为 unix 秒

推理成功给出的 `nextAt`、`lastStart`、`startAt` 与正 `expectEndAt` MUST 为与该桶 `lastStart` 及预约 `nextAt` 相同格式的 unix 秒，MUST 与当前时刻同一量级。`medianSec` 与正 `expectDurationSec` MUST 为秒级时长。系统 MUST NOT 返回毫秒、微秒或模型爆炸后的非秒级时间点或时长。

#### Scenario: 机器学习 nextAt 与 lastStart 同格式

- **WHEN** 某已发生非预约桶推理成功并给出正 `nextAt` 与 `lastStart`
- **THEN** 该 `nextAt` 与 `lastStart` MUST 同为 unix 秒
- **AND** `nextAt` MUST NOT 比 `lastStart` 多数个数量级

#### Scenario: 进行中结束时刻也是 unix 秒

- **WHEN** 非合并进行中计时给出正 `expectEndAt`
- **THEN** `startAt` 与 `expectEndAt` MUST 同为 unix 秒
- **AND** MUST NOT 把秒级 `startAt` 加上非秒级用时得到结束时刻

### Requirement: 秒级量级异常的模型 MUST 重建

盘上模型若最后学到的发生时刻或已存间隔不是 unix 秒/秒级时长量级，MUST 视为不可用于 Pro 推理。该宝宝非预约不少于 30 条时，下一次 train、infer 或 deliver MUST 按当时 ML 窗重建后再给出预测。只读 status MUST NOT 把这种模型报成已完成。重建完成前 MUST NOT 继续用该权重输出 `nextAt`。

#### Scenario: 间隔已炸的模型触发重建

- **WHEN** 盘上模型某桶已存间隔为非秒级天文数字，且该宝宝非预约不少于 30 条，随后发生 infer 或 deliver
- **THEN** 系统 MUST 按当前 ML 窗重建后再推理
- **AND** 成功响应中的 `nextAt` MUST 为 unix 秒

#### Scenario: 只读状态不把坏模型报完成

- **WHEN** 盘上模型最后发生时刻或已存间隔不是秒级量级，且只读查询 status
- **THEN** `trained` MUST 为假
- **AND** MUST NOT 因此在只读查询里改写模型文件

### Requirement: 非 unix 秒 nextAt MUST NOT 进入 1 小时留旧

Go 写回时，旧猜或 Python 给出的 `nextAt` 若不是与当前时刻同一量级的 unix 秒，MUST 视为无效。无效旧猜 MUST 立即作废，MUST NOT 套 1 小时留旧，MUST NOT 写入 `missedTips`。无效新值 MUST 视为该桶未给出。系统 MUST NOT 把无效 `nextAt` 写入 pending、展示或叫醒。

#### Scenario: 非 unix 秒旧猜立即作废

- **WHEN** 某桶上一份展示 `nextAt` 不是与当前时刻同一量级的 unix 秒，且该桶尚未记下新发生
- **THEN** 写回 MUST NOT 因 1 小时宽限继续保留该旧 `nextAt`
- **AND** 若 Python 给出 unix 秒量级的未来 `nextAt`，写回 MUST 改用该新值
- **AND** 该非 unix 秒旧猜 MUST NOT 进入 `missedTips`

#### Scenario: 非 unix 秒新值不得写回

- **WHEN** Python 某桶返回的正 `nextAt` 不是与当前时刻同一量级的 unix 秒
- **THEN** Go MUST 视为该桶本次未给出未来时刻
- **AND** MUST NOT 把该值写入 pending、展示或叫醒

## MODIFIED Requirements

### Requirement: 时刻头 SHALL 直接学习下一次完整时刻

按宝宝在线学习 MUST 让时刻头直接学习该桶下一次真实发生的完整时刻。内部标签与推理 MUST 使用相对编码，出口 `nextAt` MUST 还原为与历史 `startTime` 相同的 unix 秒，且 MUST 与该桶 `lastStart`、预约 `nextAt` 同一量级。系统 MUST NOT 再以间隔作为时刻头标签，MUST NOT 用上次发生时刻加间隔得到 `nextAt`。推理特征 MUST 包含当前时刻，MUST 包含夜间维额外特征。用量头与用时头 MUST 仍直接学习该次用量或用时，并 MUST 使用与时刻头相同的夜间维特征。1 小时超时 MUST NOT 进入模型。

#### Scenario: 出口是完整时刻秒

- **WHEN** 某已发生非预约桶推理成功并给出正 `nextAt`
- **THEN** 该 `nextAt` MUST 为 unix 秒
- **AND** MUST NOT 先输出间隔再由调用方加成时刻
- **AND** MUST 与该条 `lastStart` 同为 unix 秒量级

#### Scenario: 推理看见当前时刻

- **WHEN** 同一宝宝历史未变，仅查询时刻从上午变到下午后再次推理
- **THEN** 时刻头 MUST 能使用当前时刻作为特征
- **AND** MUST NOT 在两次查询里被规定必须给出同一个尚未发生的旧点

#### Scenario: 推理看见夜间维特征

- **WHEN** 该宝宝已有夜间开始的长睡，随后白天又记下小睡并再次推理
- **THEN** 时刻头与用时头 MUST 能使用该夜间长睡的开始钟点与用时
- **AND** MUST NOT 仅因白天记录已超过混合回看条数就把该夜间长睡从特征中丢掉

### Requirement: Python 推理 SHALL 只返回当前之后的预测 JSON

`python-prediction` 的 infer 与 deliver 在成功时 MUST 返回桶级预测 JSON，MUST 只包含仍晚于当前时刻、且为 unix 秒量级的正 `nextAt`。给不出未来时刻，或给不出 unix 秒量级时刻的桶 MUST 省略。系统 MUST NOT 因该次 infer 或 deliver 写入 Pro pending、alerts、activeEtas 或展示快照，MUST NOT 由 Python PUBLISH `app:predict:pro:notify`。

#### Scenario: 过点后的原料不再带回旧点

- **WHEN** 某桶上次猜点已早于当前时刻，且模型给出更晚的下一次时刻
- **THEN** Python 成功响应 MUST 含该更晚的正 `nextAt`
- **AND** MUST NOT 把已过点的旧猜当作本次原料 `nextAt`

#### Scenario: deliver 成功也不写 Pro 键

- **WHEN** Go 调用 deliver 且学习推理成功
- **THEN** 响应 MUST 含本次预测 JSON
- **AND** Python MUST NOT 改写 Pro Redis 数字键

#### Scenario: 无密钥拒绝且不写 Redis

- **WHEN** 请求 deliver 缺少有效内部密钥
- **THEN** 系统 MUST 拒绝
- **AND** MUST NOT 改写 Pro Redis 键

#### Scenario: infer 仍不写键

- **WHEN** Go 仅调用 infer 做语音问答
- **THEN** 系统 MUST 返回推理 JSON
- **AND** MUST NOT 因该次 infer 改写 Pro Redis

#### Scenario: 关推演后的只读推理不重建

- **WHEN** Go 因用户关闭某根推演通知 deliver 且 `mutation=none`
- **THEN** 系统 MUST 用当前模型推理并返回 JSON
- **AND** MUST NOT 仅因这次开关变更重建在线模型

#### Scenario: 非 unix 秒量级的 nextAt 省略

- **WHEN** 某桶时刻头给出的正值不是与当前时刻同一量级的 unix 秒
- **THEN** 成功响应 MUST 省略该桶
- **AND** MUST NOT 用中位数、亲和或默认间隔补一个 `nextAt`
