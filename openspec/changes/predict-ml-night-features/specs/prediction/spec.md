# Spec Delta

## MODIFIED Requirements

### Requirement: python-prediction SHALL 按宝宝在线学习

`python-prediction` MUST 按 `deviceNo` 隔离支持增量更新的模型。首训样本 MUST 为该宝宝去掉预约后按发生时刻最近最多 1000 条非预约历史，MUST 混合各事件，MUST NOT 按预测桶切开训练。预约 MUST NOT 进入学习样本。样本 MUST 从该宝宝 ML Redis 窗读取。`infer`/`train`/`status`/`deliver` MUST NOT 直写 Go Redis。`deliver` 在学习与推理成功后 MUST 返回预测 JSON。非预约合计不足 30 条时 MUST NOT 首训。首训、增量学习与重建 MUST 使用全部混合非预约样本，MUST NOT 只保留夜间记录。

#### Scenario: 满 30 条用最多 100 条首训

- **WHEN** 宝宝非预约合计不少于 30 条且尚无在线模型
- **THEN** 系统 MUST 用当时最近最多 1000 条非预约完成首训
- **AND** MUST NOT 等待攒满 1000 条才首次训练

#### Scenario: 不足 30 条不首训

- **WHEN** 最近非预约历史少于 30 条
- **THEN** 系统 MUST NOT 产出在线模型
- **AND** MUST 返回可识别的不足/未就绪结果

#### Scenario: 首训样本混合且不去桶

- **WHEN** 最近非预约记录分属睡眠、配方奶与母乳
- **THEN** 首训 MUST 使用这些混合记录
- **AND** MUST NOT 先拆成互不可见的预测桶再分别训练

#### Scenario: 白天记录仍进入学习

- **WHEN** 最近非预约同时含白天小睡、白天喂养与夜间长睡
- **THEN** 首训与增量学习 MUST 仍使用这些白天记录
- **AND** MUST NOT 只把 20:00 至次日 6:00 开始的记录留给模型

### Requirement: 时刻头 SHALL 直接学习下一次完整时刻

按宝宝在线学习 MUST 让时刻头直接学习该桶下一次真实发生的完整时刻。内部标签与推理 MUST 使用相对编码，出口 `nextAt` MUST 还原为与历史 `startTime` 相同的 unix 秒。系统 MUST NOT 再以间隔作为时刻头标签，MUST NOT 用上次发生时刻加间隔得到 `nextAt`。推理特征 MUST 包含当前时刻，MUST 包含夜间维额外特征。用量头与用时头 MUST 仍直接学习该次用量或用时，并 MUST 使用与时刻头相同的夜间维特征。1 小时超时 MUST NOT 进入模型。

#### Scenario: 出口是完整时刻秒

- **WHEN** 某已发生非预约桶推理成功并给出正 `nextAt`
- **THEN** 该 `nextAt` MUST 为 unix 秒
- **AND** MUST NOT 先输出间隔再由调用方加成时刻

#### Scenario: 推理看见当前时刻

- **WHEN** 同一宝宝历史未变，仅查询时刻从上午变到下午后再次推理
- **THEN** 时刻头 MUST 能使用当前时刻作为特征
- **AND** MUST NOT 在两次查询里被规定必须给出同一个尚未发生的旧点

#### Scenario: 推理看见夜间维特征

- **WHEN** 该宝宝已有夜间开始的长睡，随后白天又记下小睡并再次推理
- **THEN** 时刻头与用时头 MUST 能使用该夜间长睡的开始钟点与用时
- **AND** MUST NOT 仅因白天记录已超过混合回看条数就把该夜间长睡从特征中丢掉

### Requirement: 学习 SHALL 使用混合历史且出口仍按今日桶

学习 MUST 让模型接触混合事件及其用量、用时，MUST NOT 以亲和钟点权重、月龄半衰期、直方图护栏或漏记追赶作为 Pro 预测规则。推理出口 MUST 仍按今日预测桶：`mergePredict=true` 且有子的根只输出根级正 `nextAt`，MUST NOT 挂 `expectKind`、用量或用时；非合并事件在有把握时 MUST 可带 expect。模型 MUST 能在学习中使用合并根下叶子的用量或用时。某桶无法给出未来正 `nextAt` 时 MUST 省略该桶，MUST NOT 伪造时刻。`nextAt` MUST 由时刻头直接给出的完整时刻还原为 unix 秒。系统 MUST NOT 再按间隔计算 `nextAt`。夜间维 MUST 只作为额外特征，MUST NOT 替代混合历史，MUST NOT 拆成小睡与夜睡两个出口。

#### Scenario: 合并根只出根时刻

- **WHEN** 喂养根为合并预测且推理成功
- **THEN** 该根条目 MUST 含正 `nextAt`
- **AND** MUST NOT 含 `expectKind`、`expectDurationSec` 或 `expectAmount`

#### Scenario: 合并学习仍可见叶子量

- **WHEN** 合并喂养根下存在配方奶用量与母乳时长记录并完成学习
- **THEN** 学习过程 MUST 能使用这些叶子量
- **AND** 出口仍 MUST 只给根级 `nextAt`

#### Scenario: 非合并可带 expect

- **WHEN** 非合并配方奶推理成功且用量有把握
- **THEN** 该条 MUST 含正 `nextAt`、`expectKind=amount` 与正 `expectAmount`

#### Scenario: 不足六十秒的正间隔不得改写成一分钟

- **WHEN** 模型直接给出的 `nextAt` 距当前时刻不足 60 秒但仍晚于当前时刻
- **THEN** 系统 MUST 按该时刻输出，或在无法给出可用未来时刻时省略该桶
- **AND** MUST NOT 把该时刻改写成当前之后整 60 秒

#### Scenario: 睡眠出口仍是同一桶

- **WHEN** 同一睡眠桶在白天小睡后与傍晚分别推理成功
- **THEN** 两次 MUST 仍按该睡眠桶给出正 `nextAt`
- **AND** MUST NOT 改成分别输出小睡桶与夜睡桶

## ADDED Requirements

### Requirement: 推理特征 SHALL 包含夜间维额外特征

系统 MUST 按上海时区把开始时刻落在 20:00（含）至次日 6:00（不含）的非预约记录识别为夜间记录。跨过 6:00 才结束的记录，只要开始时刻属于该窗口，MUST 仍算夜间。夜间维 MUST 至少包含最近 3 次有正用时的夜间记录之开始钟点、用时、与前一次夜间用时记录的间隔，最近一夜是否出现有正用量的夜间记录，以及查询时刻距最近一次夜间用时记录开始已过多久。缺项 MUST 填 0。系统 MUST NOT 因缺少夜间样本拒绝推理。权重 MUST 由在线估计器在训练中学习，推理时 MUST NOT 人工放大夜间特征，MUST NOT 按钟点切换另一套昼夜模型。

#### Scenario: 跨过清晨的长睡仍算夜间

- **WHEN** 一条用时记录上海时区 21:00 开始、次日 8:00 结束
- **THEN** 该条 MUST 进入夜间维
- **AND** MUST NOT 仅因结束时刻晚于 6:00 而排除

#### Scenario: 白天小睡不进入夜间睡眠槽

- **WHEN** 一条用时记录上海时区 13:00 开始、15:00 结束
- **THEN** 该条 MUST NOT 作为夜间用时记录写入夜间维睡眠槽
- **AND** 该条 MUST 仍可出现在混合回看特征中

#### Scenario: 无夜间样本仍可推理

- **WHEN** 该宝宝窗内尚无夜间开始的用时记录，但模型已就绪
- **THEN** 推理 MUST 仍可返回今日桶结果
- **AND** MUST NOT 仅因夜间维为空而失败

### Requirement: 夜间维特征变更后 SHALL 重建旧模型

特征维变化后，系统 MUST 将当前在线模型版本视为新版本。低于该版本的已发布模型 MUST 视为 legacy，MUST NOT 继续用于 Pro 推理。非预约不少于 30 条时，下一次 train、infer 或 deliver MUST 按当时混合窗重建。status MUST 能识别该 legacy 状态。

#### Scenario: 旧版本文件不继续推理

- **WHEN** 磁盘上仍是特征变更前的旧版本模型，且该宝宝非预约不少于 30 条
- **THEN** 随后 infer 或 deliver MUST 重建为当前版本后再给出预测
- **AND** MUST NOT 用旧特征维模型直接推理
