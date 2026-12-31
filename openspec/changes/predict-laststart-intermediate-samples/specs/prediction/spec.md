# Spec Delta

## ADDED Requirements

### Requirement: 时刻头样本 SHALL 覆盖该叶发生与中间状态

时刻头训练 MUST 在该叶自己被记下时收集样本：查询锚 MUST 为该条开始，历史 MUST 含本行，标签 MUST 为下一次真实开始减该锚。该叶两次发生之间每出现一条其它混合非预约，MUST 再给该叶收集中间样本：查询锚 MUST 仍为该叶上次开始，历史 MUST 含这条中间记录，标签 MUST 仍为下一次真实开始减该叶上次开始，已过时长 MUST 按该查询锚计算。系统 MUST NOT 用中间记录自己的发生时刻作为该叶时刻样本查询锚。内部仍 MUST 使用相对编码，出口 `nextAt` MUST 还原为 unix 秒。

#### Scenario: 自己开始时仍收集一条

- **WHEN** 配方奶 12:00 发生、下一次真实发生在 15:10，且 13:00 又记下一条其它非预约
- **THEN** 该次配方奶时刻样本 MUST 含查询锚为 12:00、历史含 12:00 本行的一条
- **AND** 该条标签 MUST 对准 15:10

#### Scenario: 中间记录仍钉该叶上次开始

- **WHEN** 配方奶 12:00 发生、下一次真实发生在 15:10，且 13:00 又记下一条其它非预约并完成重建学习
- **THEN** 该次配方奶时刻样本 MUST 再含查询锚为 12:00、历史含 13:00 这条中间记录的一条
- **AND** 该条标签 MUST 仍对准 15:10
- **AND** MUST NOT 收集查询锚为 13:00 的配方奶时刻样本

#### Scenario: 中间样本已过时长仍为 0

- **WHEN** 某叶上次开始之后又记下其它非预约，并收集该叶中间时刻样本
- **THEN** 该样本查询锚 MUST 等于该叶上次开始
- **AND** 已过时长 MUST 为 0
- **AND** MUST NOT 按中间记录发生时刻减去上次开始来缩短剩余时间

### Requirement: 推理 SHALL 继续看见该叶上次开始之后的其它记录

时刻推理 MUST 继续用该叶上次开始做查询锚，并 MUST 继续使用当前完整混合窗，包括该叶上次开始之后记下的其它非预约。这些其它记录 MUST 仍可改变该叶 `nextAt`。系统 MUST NOT 把该叶上次开始之后的记录从推理特征里拿掉。系统 MUST NOT 用观察间隔中位数、人工上限或截断把该叶 `nextAt` 拉回往常间隔。

#### Scenario: 中间新记录仍可改该叶时刻

- **WHEN** 某叶 `lastStart` 未变，随后又记下其它非预约并再次推理
- **THEN** 该叶时刻特征 MUST 仍含这些新记录
- **AND** 该叶 `nextAt` MAY 因这些新记录而改变
- **AND** MUST NOT 仅因查询锚仍是上次开始就把新记录排除在特征之外

#### Scenario: 不得用中位数改写中间影响后的点

- **WHEN** 中间其它记录使某叶时刻头给出的 `nextAt` 偏离该叶观察间隔中位数，且该点仍晚于该叶 `lastStart` 并为 unix 秒
- **THEN** 成功响应 MUST 仍使用时刻头给出的该点
- **AND** MUST NOT 改写成中位数间隔对应的时刻

### Requirement: version 12 在线模型 MUST 作废并按近窗重建

时刻样本改为覆盖该叶发生与中间状态后，盘上 version 12 及更早的模型文件 MUST NOT 再当作可推理的当前在线模型。该宝宝非预约合计不少于 30 条时，下一次 train、infer 或 deliver MUST 按当时最近最多 1000 条非预约重建当前版本模型后再给出预测。重建完成前 MUST NOT 继续用旧权重输出 `nextAt` 或 expect。只读 status MUST NOT 把 version 12 文件报成已完成。

#### Scenario: 部署后 version 12 触发重建

- **WHEN** 盘上仍是 version 12 在线模型，且该宝宝非预约不少于 30 条，随后发生 train、infer 或 deliver
- **THEN** 系统 MUST 重建当前版本在线模型
- **AND** 成功响应中的 `nextAt` MUST 来自重建后的模型

#### Scenario: version 12 只读状态未完成

- **WHEN** 盘上仍是 version 12 在线模型且只读查询 status
- **THEN** `trained` MUST 为假
- **AND** 当下原因 MUST 能识别为旧模型
- **AND** MUST NOT 因此改写或删除该文件

## MODIFIED Requirements

### Requirement: 时刻头 SHALL 直接学习下一次完整时刻

按宝宝学习 MUST 让时刻头直接学习该叶子下一次真实发生的完整时刻。内部标签与推理 MUST 使用相对编码，出口 `nextAt` MUST 还原为与历史 `startTime` 相同的 unix 秒，且 MUST 与该叶子 `lastStart`、预约 `nextAt` 同一量级。时刻头标签 MUST 为从该叶上次开始到下一次真实发生的剩余时间。出口 `nextAt` MUST 由该叶上次开始加上该剩余时间还原。系统 MUST NOT 用观察间隔中位数、亲和或默认间隔补 `nextAt`。推理查询锚 MUST 为该叶自己的上次开始。推理特征 MUST 包含该叶上次开始时刻，MUST 包含各用量、用时事件最近一次已完成量，MUST 能看见昨夜开始的长睡即使随后已连续记下多条白天记录，MUST 能看见该叶上次开始之后记下的其它混合非预约。用量头与用时头 MUST 仍直接学习该次用量或用时，并 MUST 使用与时刻头相同的最近已完成用量、用时。系统 MUST NOT 再构造夜间维槽。系统 MUST NOT 用墙钟现在作为时刻头查询锚。1 小时超时 MUST NOT 进入模型。

#### Scenario: 出口是完整时刻秒

- **WHEN** 某已发生非预约叶子推理成功并给出正 `nextAt`
- **THEN** 该 `nextAt` MUST 为 unix 秒
- **AND** MUST NOT 先输出间隔再由调用方加成时刻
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
- **THEN** 睡眠时刻特征 MUST 仍含这两条中间记录
- **AND** 查询锚 MUST 仍为该次睡眠开始
- **AND** MUST NOT 改用这两条中间记录的发生时刻作为睡眠查询锚

### Requirement: nextAt SHALL 与该桶已观察间隔同一量级

首训或重建后，若该叶子历史相邻发生间隔明显长于 1 分钟，推理给出的 `nextAt` MUST 与该叶子已观察节律同一量级。该点 MUST 晚于该叶 `lastStart`。系统 MUST NOT 在多个叶上一律给出当前时刻之后整 60 秒。系统 MUST NOT 因时刻头爆炸而对多个已发生叶一律省略，也 MUST NOT 给出比 `lastStart` 多数个数量级的 `nextAt`。已过墙钟但仍符合该叶节律的点 MUST 仍可给出。该叶上次开始之后又记下其它非预约时，`nextAt` MAY 改变，但仍 MUST 与该叶已观察节律同一量级。

#### Scenario: 常规喂养间隔不再是加一分钟

- **WHEN** 该宝宝睡眠或喂养间隔多为数小时，且在线模型已完成首训或重建并推理成功
- **THEN** 对应叶的 `nextAt` MUST 明显晚于该叶 `lastStart` 之后 60 秒
- **AND** MUST NOT 对多个叶一律给出当前时刻之后整一分钟

#### Scenario: 重建后喂养睡眠桶重新出现

- **WHEN** 该宝宝喂养或睡眠间隔多为数小时，当前版本模型已按秒级 ML 窗重建并推理成功
- **THEN** 对应已发生叶 MUST 给出与该节律同一量级的 unix 秒 `nextAt`
- **AND** MUST NOT 只留下预约项而没有任何机器学习叶

#### Scenario: 中间记录后睡眠点仍是历史量级

- **WHEN** 该宝宝夜间长睡间隔多为数小时，睡眠上次开始后只又记下少量其它非预约，且当前版本模型已重建并推理成功
- **THEN** 睡眠 `nextAt` MUST 仍与这些已观察间隔同一量级
- **AND** MUST NOT 仅因这几条中间记录就把该点推到与该叶节律明显不符的更晚钟点

### Requirement: python-prediction SHALL 提供只读模型运维状态

`python-prediction` MUST 提供按 `deviceNo` 查询的内部只读状态接口，并 MUST 校验与 train/infer 相同的内部密钥。查询 MUST NOT 训练、MUST NOT 推理、MUST NOT 写入或替换模型文件，MUST NOT 创建该宝宝模型目录。`trained` 为真 MUST 表示盘上存在可加载的当前版本在线模型。version 12 及更早的文件 MUST NOT 使 `trained` 为真。

#### Scenario: 无密钥拒绝

- **WHEN** 状态查询缺少有效内部密钥
- **THEN** prediction MUST 拒绝该请求

#### Scenario: 查询不写盘

- **WHEN** 运维侧按 `deviceNo` 查询尚无模型目录的宝宝
- **THEN** 响应 MUST 表明未完成
- **AND** MUST NOT 因此创建模型文件或目录

#### Scenario: 旧 MLP 文件不算已完成

- **WHEN** 盘上只有 version 12 或更早的在线模型文件且只读查询成功
- **THEN** `trained` MUST 为假
- **AND** MUST NOT 因此改写或删除该文件
