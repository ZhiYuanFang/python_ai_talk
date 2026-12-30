# Spec Delta

## ADDED Requirements

### Requirement: 用量用时 SHALL 按叶分头且仍看混合特征

用时头与用量头 MUST 按叶子分开学习。某叶的用时样本 MUST 只进入该叶用时头，某叶的用量样本 MUST 只进入该叶用量头。时刻头 MUST 仍是一宝宝一份。各叶用量头、用时头 MUST 使用与时刻头相同的混合特征，MUST 能看见其它叶子最近已完成的用量和用时。系统 MUST NOT 让某叶用量或用时头只看见该叶自己的历史。某叶对应头样本不足 2 条时 MUST 视为未拟合，MUST 省略该叶 expect，MUST NOT 借用其它叶子的头填格。

#### Scenario: 睡眠用时不与母乳共用一头

- **WHEN** 窗内同时有多条已结束睡眠与已结束母乳，并完成重建学习
- **THEN** 睡眠用时样本 MUST 只用于睡眠用时头
- **AND** 母乳用时样本 MUST 只用于母乳用时头
- **AND** MUST NOT 再用同一个用时头同时拟合这两类标签

#### Scenario: 睡眠用时头仍看见喂奶量与母乳时长

- **WHEN** 该宝宝最近已有配方奶用量与母乳用时，随后推理睡眠用时
- **THEN** 该次睡眠用时特征 MUST 含这次配方奶用量与母乳用时
- **AND** MUST NOT 只把这些量留给配方奶或母乳自己的头

#### Scenario: 配方奶用量头仍看见睡眠用时

- **WHEN** 该宝宝最近有一次已结束的睡眠用时，随后推理配方奶用量
- **THEN** 该次配方奶用量特征 MUST 含这次睡眠用时
- **AND** MUST NOT 因用量头按叶分开而丢掉睡眠用时

#### Scenario: 样本不足不借其它叶的头

- **WHEN** 某用时叶已结束样本不足 2 条，其它用时叶样本足够
- **THEN** 该叶出口 MUST 省略 duration expect
- **AND** MUST NOT 用其它叶子的用时头给出该叶 `expectDurationSec`

### Requirement: 用量用时样本 SHALL 使用开始前历史

用量、用时训练样本 MUST 用该条开始时刻之前已经完成的历史构造特征。系统 MUST NOT 把本条自己的用量或用时写入当次混合回看或钉扎槽。查询锚 MUST 为该条开始时刻。推理仍 MUST 以当前时刻为查询锚，并继续使用当时已完成的跨叶用量、用时。

#### Scenario: 睡眠样本看不见本条自己的用时

- **WHEN** 一条睡眠 19:13 开始、次日清晨结束，并作为用时样本进入学习
- **THEN** 该条特征 MUST 只含 19:13 之前已完成的用量与用时
- **AND** MUST NOT 把这次睡眠自己的用时写入当次 tape 或睡眠钉扎槽

#### Scenario: 配方奶样本看不见本条自己的用量

- **WHEN** 一条配方奶记下正用量并作为用量样本进入学习
- **THEN** 该条特征 MUST 只含该条开始前已完成的用量与用时
- **AND** MUST NOT 把这次配方奶自己的用量写入当次 tape 或配方奶钉扎槽

### Requirement: version 10 在线模型 MUST 作废并按近窗重建

用量、用时改为按叶分头后，盘上 version 10 及更早的模型文件 MUST NOT 再当作可推理的当前在线模型。该宝宝非预约合计不少于 30 条时，下一次 train、infer 或 deliver MUST 按当时最近最多 1000 条非预约重建当前版本模型后再给出预测。重建完成前 MUST NOT 继续用旧权重输出 `nextAt` 或 expect。只读 status MUST NOT 把 version 10 文件报成已完成。

#### Scenario: 部署后 version 10 触发重建

- **WHEN** 盘上仍是 version 10 在线模型，且该宝宝非预约不少于 30 条，随后发生 train、infer 或 deliver
- **THEN** 系统 MUST 重建当前版本在线模型
- **AND** 成功响应中的 `nextAt` MUST 来自重建后的模型

#### Scenario: version 10 只读状态未完成

- **WHEN** 盘上仍是 version 10 在线模型且只读查询 status
- **THEN** `trained` MUST 为假
- **AND** 当下原因 MUST 能识别为旧模型
- **AND** MUST NOT 因此改写或删除该文件

## MODIFIED Requirements

### Requirement: 时刻头 SHALL 直接学习下一次完整时刻

按宝宝学习 MUST 让时刻头直接学习该叶子下一次真实发生的完整时刻。内部标签与推理 MUST 使用相对编码，出口 `nextAt` MUST 还原为与历史 `startTime` 相同的 unix 秒，且 MUST 与该叶子 `lastStart`、预约 `nextAt` 同一量级。系统 MUST NOT 再以间隔作为时刻头标签，MUST NOT 用上次发生时刻加间隔得到 `nextAt`。训练 MUST 使用该叶上次发生之后的查询锚。推理特征 MUST 包含当前时刻，MUST 包含各用量、用时事件最近一次已完成量，MUST 能看见昨夜开始的长睡即使随后已连续记下多条白天记录。各叶用量头与用时头 MUST 仍直接学习该叶该次用量或用时，并 MUST 使用与时刻头相同的混合特征与最近已完成用量、用时。系统 MUST NOT 再构造夜间维槽。1 小时超时 MUST NOT 进入模型。

#### Scenario: 出口是完整时刻秒

- **WHEN** 某已发生非预约叶子推理成功并给出正 `nextAt`
- **THEN** 该 `nextAt` MUST 为 unix 秒
- **AND** MUST NOT 先输出间隔再由调用方加成时刻
- **AND** MUST 与该条 `lastStart` 同为 unix 秒量级

#### Scenario: 推理看见当前时刻

- **WHEN** 同一宝宝历史未变，仅查询时刻从上午变到下午后再次推理
- **THEN** 时刻头 MUST 能使用当前时刻作为特征
- **AND** MUST NOT 在两次查询里被规定必须给出同一个尚未发生的旧点

#### Scenario: 推理看见夜间维特征

- **WHEN** 该宝宝昨夜有一次开始于 19:13 的长睡，随后白天又记下多条非预约并再次推理
- **THEN** 时刻头与用时头 MUST 能使用该次长睡的开始钟点与用时
- **AND** MUST NOT 仅因白天记录已超过 8 条就把该长睡从特征中丢掉
- **AND** MUST NOT 仅因开始钟点早于 20:00 而不让模型看见该条

#### Scenario: 推理看见跨事件最近用量用时

- **WHEN** 该宝宝最近已有配方奶用量与睡眠用时，且随后又记下多条其它非预约后再次推理
- **THEN** 时刻头、用时头与用量头 MUST 仍能使用这些最近已完成量
- **AND** MUST NOT 只让被预测的那一个叶子看见自己的量

### Requirement: 推理特征 SHALL 钉住各用量用时事件最近已完成量

按宝宝学习与推理的当次特征 MUST 钉住各用量、用时事件最近一次已完成的量。用量事件 MUST 钉最近一次正用量，用时事件 MUST 钉最近一次正用时。进行中且尚无结束的用时 MUST NOT 当作已完成用时。缺项 MUST 填 0。这些钉扎量 MUST 对所有预测叶子可见，也 MUST 对各叶用量头、用时头可见。系统 MUST NOT 按事件是否为睡眠另开一套钉扎规则，MUST NOT 按 20:00 至次日 6:00 决定钉不钉。权重 MUST 由估计器学习。系统 MUST NOT 人工规定下次时刻必须后移，MUST NOT 在推理时放大这些钉扎量。

#### Scenario: 回看被挤出后仍看见白天用量用时

- **WHEN** 该宝宝刚记下配方奶用量与白天睡眠用时，随后又连续记下不少于 8 条其它非预约，并再次推理
- **THEN** 当次特征 MUST 仍含该次配方奶用量与该次白天睡眠用时
- **AND** MUST NOT 仅因这些记录已离开最近 8 条就把它们从当次特征丢掉

#### Scenario: 睡眠特征能看见配方奶用量

- **WHEN** 该宝宝最近有一次已完成的配方奶用量，随后推理睡眠
- **THEN** 该次睡眠推理特征 MUST 含这次配方奶用量
- **AND** MUST NOT 只把用量留给配方奶自己的推理

#### Scenario: 配方奶特征能看见睡眠用时

- **WHEN** 该宝宝最近有一次已结束的睡眠用时，随后推理配方奶
- **THEN** 该次配方奶推理特征 MUST 含这次睡眠用时
- **AND** MUST NOT 按是否睡眠决定要不要钉住该用时

#### Scenario: 进行中用时不冒充已完成

- **WHEN** 一条用时记录已开始但尚无结束时刻，并再次推理
- **THEN** 该条 MUST NOT 作为已完成用时写入对应钉扎槽
- **AND** 该记录结束并写回后，当次特征 MUST 能改用这次正用时

#### Scenario: 不规定长觉或吃多必须后移

- **WHEN** 最近一次睡眠用时长于以往，或最近一次配方奶用量大于以往，且模型已就绪并推理成功
- **THEN** 系统 MUST 仍只按时刻头给出的未来 `nextAt` 出口
- **AND** MUST NOT 仅因这次用时或用量更大就把 `nextAt` 人工改晚

### Requirement: 非合并 expect SHALL 与已观察用时用量同一量级

用时、用量在有把握时 MUST 与该叶已观察用时、用量同一量级。根条目若带 expect，MUST 使用其胜出叶子的 expect。已观察睡眠用时多为数十分钟到数小时时，MUST NOT 给出个位数秒，也 MUST NOT 给出接近母乳分钟级的睡眠用时。已观察配方奶用量多为数十到数百时，MUST NOT 给出个位数用量。

#### Scenario: 睡眠用时不再是个位数秒

- **WHEN** 睡眠已有多条已结束记录，用时多为数十分钟到数小时，且推理成功并带 duration expect
- **THEN** `expectDurationSec` MUST 与这些已观察用时同一量级
- **AND** MUST NOT 给出个位数秒

#### Scenario: 睡眠用时不再落到母乳分钟级

- **WHEN** 睡眠已结束用时多为数十分钟到数小时，母乳已结束用时多为数分钟，且睡眠推理成功并带 duration expect
- **THEN** 睡眠 `expectDurationSec` MUST 与该叶已观察睡眠用时同一量级
- **AND** MUST NOT 给出接近母乳常见用时的分钟级秒数

#### Scenario: 配方奶用量不再是个位数

- **WHEN** 配方奶已有多条用量记录，用量多为数十到数百，且作为胜出子推理成功并带 amount expect
- **THEN** `expectAmount` MUST 与这些已观察用量同一量级
- **AND** MUST NOT 给出个位数用量

### Requirement: python-prediction SHALL 提供只读模型运维状态

`python-prediction` MUST 提供按 `deviceNo` 查询的内部只读状态接口，并 MUST 校验与 train/infer 相同的内部密钥。查询 MUST NOT 训练、MUST NOT 推理、MUST NOT 写入或替换模型文件，MUST NOT 创建该宝宝模型目录。`trained` 为真 MUST 表示盘上存在可加载的当前版本在线模型。version 10 及更早的文件 MUST NOT 使 `trained` 为真。

#### Scenario: 无密钥拒绝

- **WHEN** 状态查询缺少有效内部密钥
- **THEN** prediction MUST 拒绝该请求

#### Scenario: 查询不写盘

- **WHEN** 运维侧按 `deviceNo` 查询尚无模型目录的宝宝
- **THEN** 响应 MUST 表明未完成
- **AND** MUST NOT 因此创建模型文件或目录

#### Scenario: 旧 MLP 文件不算已完成

- **WHEN** 盘上只有 version 10 或更早的在线模型文件且只读查询成功
- **THEN** `trained` MUST 为假
- **AND** MUST NOT 因此改写或删除该文件
