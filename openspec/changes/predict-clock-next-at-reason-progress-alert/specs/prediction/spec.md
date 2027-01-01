# Spec Delta

## ADDED Requirements

### Requirement: 时刻特征 SHALL 只用钟点而不用间隔

按宝宝学习与推理的时刻特征 MUST 使用各条记录自己的开始时刻、小时、星期、用量、用时与叶子身份。系统 MUST NOT 把相邻记录间隔、该叶上次间隔或已过时长写入时刻特征。查询锚 MUST 仍为该叶上次开始。该叶上次开始之后的其它非预约 MUST 仍可进入特征并改变 `nextAt`。

#### Scenario: 特征不再含间隔维

- **WHEN** 某已发生非预约叶完成当前版本重建并推理
- **THEN** 该次时刻特征 MUST 含各条记录自己的开始钟点
- **AND** MUST NOT 含相邻间隔、该叶上次间隔或已过时长

#### Scenario: 中间记录仍可改点

- **WHEN** 某叶 `lastStart` 未变，随后又记下其它非预约并再次推理
- **THEN** 该叶时刻特征 MUST 仍含这些新记录的开始钟点
- **AND** 该叶 `nextAt` MAY 因这些新记录而改变

### Requirement: 叶子原因 SHALL 用本来预计与其它事件的钟点叙事

每条成功给出正 `nextAt` 的非预约叶 MUST 带原因。本来预计 MUST 为该叶上次开始之后、其它记录出现之前的那次推理所给出的时刻，有 expect 时 MUST 含该次用量或用时。当前预计 MUST 为完整窗推理结果。其它事件 MUST 只从该叶上次开始之后的记录中选取，最多 3 条。原因 MUST 能读出本来预计、出现的其它情况、以及调整后的时刻与用量或用时。系统 MUST NOT 在原因中写入中位间隔或 `nextAt` 减 `lastStart`。

#### Scenario: 无后续其它记录时本来预计等于当前预计

- **WHEN** 某叶上次开始之后没有其它非预约，且该叶推理成功
- **THEN** 该条原因中的本来预计时刻 MUST 等于当前 `nextAt`
- **AND** MUST NOT 编造其它事件影响

#### Scenario: 有后续其它记录时给出调整叙事

- **WHEN** 某叶上次开始之后又记下其它非预约，且完整窗推理后的 `nextAt` 或 expect 与本来预计不同
- **THEN** 原因 MUST 含本来预计时刻
- **AND** MUST 含不超过 3 条其它事件
- **AND** MUST 含调整后的当前 `nextAt`
- **AND** MUST NOT 只给出间隔秒数而不给钟点

### Requirement: Pro 告警 SHALL 在 CUD 时对比今天此刻与往常进度

非预约 CUD 写回时，系统 MUST 按根比较今天从上海 0 点到本次 CUD 时刻已完成的次数、用量或用时，与模型给出的近 7 个上海闭合日到同一钟点的往常进度。相对往常上下浮动超过 30% 时 MUST 给出告警，提醒家长关注该根。往常进度为 0，或次数往常进度小于 1 时，MUST NOT 因该指标警告。告警 MUST 点名本次判断所依据的时刻。系统 MUST NOT 仅因墙钟前进、快照刷新、关推演、ensure 或切轨而重算告警。系统 MUST NOT 产出 `long_gap`、`short_gap` 或 `overdue`，MUST NOT 使用中位间隔，MUST NOT 在文案中写就医。

#### Scenario: CUD 后进度偏离超过 30% 则警告

- **WHEN** 一次非预约 CUD 写回时，某根今天此刻累计用量相对模型给出的往常进度偏离超过 30%，且往常进度不接近 0
- **THEN** 展示 `alerts` MUST 含该根告警
- **AND** 文案 MUST 提醒关注该根
- **AND** MUST 含本次判断所依据的时刻
- **AND** MUST NOT 写就医

#### Scenario: 往常接近 0 不警告

- **WHEN** 一次非预约 CUD 写回时，某根模型给出的往常次数进度小于 1，或往常用量或用时进度为 0
- **THEN** MUST NOT 仅因该指标与今天此刻的对比给出警告

#### Scenario: 刷新不重算告警

- **WHEN** 已选用 Pro 的快照刷新写回成功，且期间没有新的非预约 CUD
- **THEN** 展示 `alerts` MUST 仍为上一份 CUD 告警
- **AND** MUST NOT 仅因当前墙钟已变化而重算进度告警

### Requirement: version 13 在线模型 MUST 作废并按近窗重建

特征、时刻标签与进度头变化后，盘上 version 13 及更早的模型文件 MUST NOT 再当作可推理的当前在线模型。该宝宝非预约合计不少于 30 条时，下一次 train、infer 或 deliver MUST 按当时最近最多 1000 条非预约重建当前版本模型后再给出预测。重建完成前 MUST NOT 继续用旧权重输出 `nextAt` 或 expect。只读 status MUST NOT 把 version 13 文件报成已完成。

#### Scenario: 部署后 version 13 触发重建

- **WHEN** 盘上仍是 version 13 在线模型，且该宝宝非预约不少于 30 条，随后发生 train、infer 或 deliver
- **THEN** 系统 MUST 重建当前版本在线模型
- **AND** 成功响应中的 `nextAt` MUST 来自重建后的模型

#### Scenario: version 13 只读状态未完成

- **WHEN** 盘上仍是 version 13 在线模型且只读查询 status
- **THEN** `trained` MUST 为假
- **AND** 当下原因 MUST 能识别为旧模型
- **AND** MUST NOT 因此改写或删除该文件

## MODIFIED Requirements

### Requirement: 时刻头 SHALL 直接学习下一次完整时刻

按宝宝学习 MUST 让时刻头直接学习该叶子下一次真实发生的完整时刻。标签 MUST 为该次真实 `startTime`，或相对固定原点的钟点编码。出口 `nextAt` MUST 等于时刻头给出的该完整时刻，MUST 为与历史 `startTime` 相同的 unix 秒，且 MUST 与该叶子 `lastStart`、预约 `nextAt` 同一量级。系统 MUST NOT 以剩余秒或间隔作为时刻头标签，MUST NOT 用上次发生时刻加剩余秒或间隔得到 `nextAt`。推理查询锚 MUST 为该叶自己的上次开始。推理特征 MUST 包含该叶上次开始时刻，MUST 包含各用量、用时事件最近一次已完成量，MUST 能看见昨夜开始的长睡即使随后已连续记下多条白天记录，MUST 能看见该叶上次开始之后记下的其它混合非预约。用量头与用时头 MUST 仍直接学习该次用量或用时，并 MUST 使用与时刻头相同的最近已完成用量、用时。系统 MUST NOT 再构造夜间维槽。系统 MUST NOT 用墙钟现在作为时刻头查询锚。1 小时超时 MUST NOT 进入模型。

#### Scenario: 出口是完整时刻秒

- **WHEN** 某已发生非预约叶子推理成功并给出正 `nextAt`
- **THEN** 该 `nextAt` MUST 为 unix 秒
- **AND** MUST 等于时刻头直接给出的完整时刻
- **AND** MUST NOT 先输出剩余秒或间隔再加成时刻
- **AND** MUST 与该条 `lastStart` 同为 unix 秒量级

#### Scenario: 推理看见当前时刻

- **WHEN** 同一宝宝该叶 `lastStart` 与混合历史都未变，仅查询墙钟从上午变到下午后再次推理
- **THEN** 时刻头 MUST 使用该叶上次开始作为查询锚
- **AND** 两次查询 MUST 给出同一个 `nextAt`
- **AND** MUST NOT 因墙钟已到下午而改用当前时刻作为查询锚

#### Scenario: 推理看见夜间维特征

- **WHEN** 该宝宝昨夜有一次开始于 19:13 的长睡，随后白天又记下多条非预约并再次推理
- **THEN** 时刻头与用时头 MUST 能使用该次长睡的开始钟点与用时
- **AND** MUST NOT 仅因白天记录已超过 8 条就把该长睡从特征中丢掉
- **AND** MUST NOT 仅因开始钟点早于 20:00 而不让模型看见该条

#### Scenario: 推理看见跨事件最近用量用时

- **WHEN** 该宝宝最近已有配方奶用量与睡眠用时，且随后又记下多条其它非预约后再次推理
- **THEN** 时刻头、用时头与用量头 MUST 仍能使用这些最近已完成量
- **AND** MUST NOT 只让被预测的那一个叶子看见自己的量

#### Scenario: 推理看见上次开始之后的其它记录

- **WHEN** 睡眠上次开始之后又记下 AD 与拉屎，且再次推理睡眠
- **THEN** 睡眠时刻特征 MUST 仍含这两条中间记录的开始钟点
- **AND** 查询锚 MUST 仍为该次睡眠开始
- **AND** MUST NOT 改用这两条中间记录的发生时刻作为睡眠查询锚

### Requirement: 混合尺度特征下时刻头 SHALL 仍给出历史量级时刻

首训或重建后，时刻头 MUST 在钟点特征上直接给出 unix 秒量级的 `nextAt`。特征中同时存在接近 0 到 1 的钟点维与各条记录自己的开始时刻时，系统 MUST NOT 把时刻头训成非 unix 秒量级，MUST NOT 因此对全部已发生非预约叶一律省略。给不出合法时刻的叶 MUST 省略，MUST NOT 用中位数、亲和、默认间隔或截断爆炸值补时刻。已早于当前墙钟但仍晚于该叶 `lastStart` 的点 MUST 仍可出口。

#### Scenario: 含跨天长间隔的窗重建后仍给出 unix 秒时刻

- **WHEN** 该宝宝 ML 窗内时刻已是 unix 秒，且至少一叶相邻发生相距达到数十天，随后完成当前版本首训或重建并推理成功
- **THEN** 成功响应 MUST 含至少一个已发生非预约叶的正 `nextAt`
- **AND** 这些 `nextAt` MUST 为与该叶 `lastStart` 同一量级的 unix 秒
- **AND** MUST NOT 对全部已发生非预约叶一律省略

#### Scenario: 爆炸偏移不得补点

- **WHEN** 某叶子时刻头给出的值无法还原为晚于该叶 `lastStart` 的 unix 秒
- **THEN** 系统 MUST 省略该叶条目
- **AND** MUST NOT 用中位数、亲和、默认间隔或截断后的数字写入该叶 `nextAt`

### Requirement: 推理结果含结构化节律告警

写回后的 Pro 告警 MUST 能为每个需要关注的非预约根附带结构化告警列表。每条 MUST 含 `level`、`eventId`、`code`、`message`。列表 MUST 可按重要性排序，供客户端展示最重要一条与全文。告警 MUST 只在非预约 CUD 写回时按今天此刻相对往常进度重算。`code` MUST 表示进度偏离，MUST NOT 再使用 `long_gap` 或 `short_gap`。系统 MUST NOT 产出 `code=overdue`，MUST NOT 因当前时间已晚于 `nextAt` 而写入「已超过预计时刻」类预警。告警 `message` MUST 点名本次判断所依据的时刻，MUST 提醒家长关注对应根，MUST NOT 写就医。关闭推演根上的告警 MUST 仍可留在展示快照中。

#### Scenario: 多条告警可排序

- **WHEN** 一次非预约 CUD 写回判定同一宝宝有不少于两条进度告警
- **THEN** 响应 MUST 给出可比较 `level` 的结构化列表
- **AND** MUST NOT 只返回无法拆分的整段自然语言而不带 `eventId`/`code`

#### Scenario: 过期不再出 overdue 预警

- **WHEN** 某开启推演叶的 `nextAt` 已早于当前时间
- **THEN** Pro `alerts` MUST NOT 含该叶 `code=overdue`
- **AND** MUST NOT 仅因该点已过而新增进度告警

#### Scenario: 关闭根告警仍留在展示

- **WHEN** 某根推演已关闭，且该根在最近一次 CUD 进度判断中仍构成告警
- **THEN** 展示快照 `alerts` MUST 仍可含该根告警
- **AND** MUST NOT 仅因关推演而在写键前丢掉该条
