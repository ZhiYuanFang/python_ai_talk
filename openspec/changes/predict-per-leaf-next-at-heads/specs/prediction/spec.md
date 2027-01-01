# Spec Delta

## ADDED Requirements

### Requirement: 时刻头 SHALL 按叶分开

按宝宝学习 MUST 为每个已发生非预约叶单独拟合时刻头。每叶时刻头 MUST 只使用该叶自己的时刻样本，包括该叶自己开始时的样本，以及该叶上次开始之后、对该叶可见的其它记录所补的中间样本。系统 MUST NOT 再把各叶时刻样本倒进同一个共享时刻头。某叶推理 MUST 只使用该叶自己的时刻头。

#### Scenario: 两叶时刻头互不混样本

- **WHEN** 同一宝宝配方奶与睡眠都已发生，且完成当前版本首训或重建
- **THEN** 配方奶时刻头 MUST 只含配方奶自己的时刻样本
- **AND** 睡眠时刻头 MUST 只含睡眠自己的时刻样本
- **AND** MUST NOT 再用一份共享时刻头同时给出这两叶的 `nextAt`

#### Scenario: 推理只用该叶自己的时刻头

- **WHEN** 配方奶与睡眠都能给出晚于各自 `lastStart` 的时刻，且再次推理成功
- **THEN** 配方奶 `nextAt` MUST 等于配方奶时刻头直接给出的完整时刻
- **AND** 睡眠 `nextAt` MUST 等于睡眠时刻头直接给出的完整时刻
- **AND** MUST NOT 借用另一叶的时刻头

### Requirement: 叶子预估 SHALL 只考虑自身与影响名单

对某个预测叶子，学习、推理特征、钉扎量、中间样本、本来预计与原因中的其它事件，MUST 只考虑该叶自身，以及该叶 `influenceEventIds` 列出的事件。空名单 MUST 只考虑自身。名单外事件 MUST NOT 进入该叶时刻特征、中间样本、钉扎量或原因影响。用量头与用时头 MUST 继续遵循同一份名单。

#### Scenario: 空名单只看自身

- **WHEN** 某已发生非预约叶的 `influenceEventIds` 为空，且该宝宝随后又记下其它非预约并再次推理该叶
- **THEN** 该叶时刻特征、中间样本与原因影响 MUST 只含该叶自身记录
- **AND** MUST NOT 因这些名单外记录改变该叶时刻特征

#### Scenario: 名单内事件仍可进入该叶预估

- **WHEN** 睡眠叶 `influenceEventIds` 含配方奶，该宝宝最近有配方奶用量，随后推理睡眠
- **THEN** 该次睡眠推理特征 MUST 能看见这次配方奶
- **AND** 睡眠上次开始之后若又记下配方奶，该条 MUST 仍可进入睡眠中间样本与原因影响

#### Scenario: 名单外事件不进入该叶预估

- **WHEN** 配方奶叶 `influenceEventIds` 不含睡眠，该宝宝最近有一次已结束的睡眠用时，随后推理配方奶
- **THEN** 该次配方奶推理特征 MUST NOT 含这次睡眠用时
- **AND** 配方奶上次开始之后若又记下睡眠，该条 MUST NOT 进入配方奶中间样本或原因影响

### Requirement: version 14 在线模型 MUST 作废并按近窗重建

时刻头改为按叶存储后，盘上 version 14 及更早的模型文件 MUST NOT 再当作可推理的当前在线模型。该宝宝非预约合计不少于 30 条时，下一次 train、infer 或 deliver MUST 按当时最近最多 1000 条非预约重建当前版本模型后再给出预测。重建完成前 MUST NOT 继续用旧权重输出 `nextAt` 或 expect。只读 status MUST NOT 把 version 14 文件报成已完成。

#### Scenario: 部署后 version 14 触发重建

- **WHEN** 盘上仍是 version 14 在线模型，且该宝宝非预约不少于 30 条，随后发生 train、infer 或 deliver
- **THEN** 系统 MUST 重建当前版本在线模型
- **AND** 成功响应中的 `nextAt` MUST 来自重建后的按叶时刻头

#### Scenario: version 14 只读状态未完成

- **WHEN** 盘上仍是 version 14 在线模型且只读查询 status
- **THEN** `trained` MUST 为假
- **AND** 当下原因 MUST 能识别为旧模型
- **AND** MUST NOT 因此改写或删除该文件

## MODIFIED Requirements

### Requirement: 时刻头 SHALL 直接学习下一次完整时刻

按宝宝学习 MUST 让每叶自己的时刻头直接学习该叶下一次真实发生的完整时刻。标签 MUST 为该次真实 `startTime` 或相对固定原点的钟点编码。出口 `nextAt` MUST 等于该叶时刻头给出的完整时刻，MUST 为与历史 `startTime` 相同的 unix 秒。系统 MUST NOT 以间隔作为时刻头标签，MUST NOT 用上次发生时刻加间隔得到 `nextAt`。推理查询锚 MUST 为该叶上次开始。推理特征 MUST 含该叶上次开始，MUST 含该叶可见集合内最近已完成用量用时，MUST 能看见该叶上次开始之后、对该叶可见的其它非预约。用量头与用时头 MUST 仍直接学习该次用量或用时。系统 MUST NOT 用共享头、其它叶时刻头、中位数或间隔补点。系统 MUST NOT 用墙钟现在作为查询锚。1 小时超时 MUST NOT 进入模型。

#### Scenario: 出口是完整时刻秒

- **WHEN** 某已发生非预约叶子推理成功并给出正 `nextAt`
- **THEN** 该 `nextAt` MUST 为 unix 秒
- **AND** MUST 等于该叶自己的时刻头直接给出的完整时刻
- **AND** MUST NOT 先输出剩余秒或间隔再加成时刻
- **AND** MUST 与该条 `lastStart` 同为 unix 秒量级

#### Scenario: 推理看见当前时刻

- **WHEN** 同一宝宝该叶 `lastStart` 与混合历史都未变，仅查询墙钟从上午变到下午后再次推理
- **THEN** 该叶时刻头 MUST 使用该叶上次开始作为查询锚
- **AND** 两次查询 MUST 给出同一个 `nextAt`
- **AND** MUST NOT 因墙钟已到下午而改用当前时刻作为查询锚

#### Scenario: 推理看见夜间维特征

- **WHEN** 该宝宝昨夜有一次开始于 19:13 的长睡，该长睡对该叶可见，随后白天又记下多条非预约并再次推理该叶
- **THEN** 该叶时刻头与用时头 MUST 能使用该次长睡的开始钟点与用时
- **AND** MUST NOT 仅因白天记录已超过 8 条就把该长睡从特征中丢掉
- **AND** MUST NOT 仅因开始钟点早于 20:00 而不让模型看见该条

#### Scenario: 推理看见跨事件最近用量用时

- **WHEN** 该宝宝最近已有配方奶用量与睡眠用时，睡眠对配方奶可见且配方奶对睡眠可见，且随后又记下多条其它非预约后再次推理
- **THEN** 对应叶的时刻头、用时头与用量头 MUST 仍能使用这些对该叶可见的最近已完成量
- **AND** MUST NOT 只让被预测的那一个叶子看见自己的量

#### Scenario: 推理看见上次开始之后的其它记录

- **WHEN** 睡眠上次开始之后又记下对该叶可见的 AD 与拉屎，且再次推理睡眠
- **THEN** 睡眠时刻特征 MUST 仍含这两条中间记录的开始钟点
- **AND** 查询锚 MUST 仍为该次睡眠开始
- **AND** MUST NOT 改用这两条中间记录的发生时刻作为睡眠查询锚

### Requirement: 混合尺度特征下时刻头 SHALL 仍给出历史量级时刻

首训或重建后，每叶自己的时刻头 MUST 在钟点特征上直接给出 unix 秒量级的 `nextAt`。特征中同时存在接近 0 到 1 的钟点维与各条记录自己的开始时刻时，系统 MUST NOT 把该叶时刻头训成非 unix 秒量级，MUST NOT 因此对全部已发生非预约叶一律省略。给不出合法时刻的叶 MUST 省略，MUST NOT 用共享头、其它叶时刻头、中位数、亲和、默认间隔或截断爆炸值补时刻。已早于当前墙钟但仍晚于该叶 `lastStart` 的点 MUST 仍可出口。

#### Scenario: 含跨天长间隔的窗重建后仍给出 unix 秒时刻

- **WHEN** 该宝宝 ML 窗内时刻已是 unix 秒，且至少一叶相邻发生相距达到数十天，随后完成当前版本首训或重建并推理成功
- **THEN** 成功响应 MUST 含至少一个已发生非预约叶的正 `nextAt`
- **AND** 这些 `nextAt` MUST 为与该叶 `lastStart` 同一量级的 unix 秒
- **AND** MUST NOT 对全部已发生非预约叶一律省略

#### Scenario: 爆炸偏移不得补点

- **WHEN** 某叶子时刻头给出的值无法还原为晚于该叶 `lastStart` 的 unix 秒
- **THEN** 系统 MUST 省略该叶条目
- **AND** MUST NOT 用共享头、其它叶时刻头、中位数、亲和、默认间隔或截断后的数字写入该叶 `nextAt`

#### Scenario: 样本不足不得借用其它叶时刻头

- **WHEN** 某已发生非预约叶自己的时刻样本不足，或该叶时刻头给不出晚于其 `lastStart` 的合法时刻
- **THEN** 系统 MUST 省略该叶
- **AND** MUST NOT 改用共享时刻头或其它叶的时刻头补该叶 `nextAt`

### Requirement: 推理特征 SHALL 钉住各用量用时事件最近已完成量

按宝宝学习与推理的当次特征 MUST 钉住该叶可见集合内各用量、用时事件最近一次已完成的量。可见集合 MUST 为该叶自身加上该叶 `influenceEventIds`。用量事件 MUST 钉最近一次正用量，用时事件 MUST 钉最近一次正用时。进行中且尚无结束的用时 MUST NOT 当作已完成用时。缺项与名单外事件 MUST 填 0。系统 MUST NOT 再让名单外事件的钉扎量对该叶可见。系统 MUST NOT 按事件是否为睡眠另开一套钉扎规则，MUST NOT 按 20:00 至次日 6:00 决定钉不钉。权重 MUST 由估计器学习。系统 MUST NOT 人工规定下次时刻必须后移，MUST NOT 在推理时放大这些钉扎量。

#### Scenario: 回看被挤出后仍看见白天用量用时

- **WHEN** 该宝宝刚记下对该叶可见的配方奶用量与白天睡眠用时，随后又连续记下不少于 8 条其它非预约，并再次推理该叶
- **THEN** 当次特征 MUST 仍含该次对该叶可见的配方奶用量与白天睡眠用时
- **AND** MUST NOT 仅因这些记录已离开最近 8 条就把它们从当次特征丢掉

#### Scenario: 睡眠特征能看见配方奶用量

- **WHEN** 该宝宝最近有一次已完成的配方奶用量，睡眠叶 `influenceEventIds` 含配方奶，随后推理睡眠
- **THEN** 该次睡眠推理特征 MUST 含这次配方奶用量
- **AND** MUST NOT 只把用量留给配方奶自己的推理

#### Scenario: 配方奶特征能看见睡眠用时

- **WHEN** 该宝宝最近有一次已结束的睡眠用时，配方奶叶 `influenceEventIds` 含睡眠，随后推理配方奶
- **THEN** 该次配方奶推理特征 MUST 含这次睡眠用时
- **AND** MUST NOT 按是否睡眠决定要不要钉住该用时

#### Scenario: 名单外用量用时不得钉进该叶

- **WHEN** 配方奶叶 `influenceEventIds` 不含睡眠，该宝宝最近有一次已结束的睡眠用时，随后推理配方奶
- **THEN** 该次配方奶推理特征中的睡眠用时钉扎 MUST 为 0
- **AND** MUST NOT 把这次睡眠用时当作配方奶可见的最近已完成量

#### Scenario: 进行中用时不冒充已完成

- **WHEN** 一条对该叶可见的用时记录已开始但尚无结束时刻，并再次推理该叶
- **THEN** 该条 MUST NOT 作为已完成用时写入对应钉扎槽
- **AND** 该记录结束并写回后，当次特征 MUST 能改用这次正用时

#### Scenario: 不规定长觉或吃多必须后移

- **WHEN** 最近一次对该叶可见的睡眠用时长于以往，或最近一次对该叶可见的配方奶用量大于以往，且模型已就绪并推理成功
- **THEN** 系统 MUST 仍只按该叶时刻头给出的未来 `nextAt` 出口
- **AND** MUST NOT 仅因这次用时或用量更大就把 `nextAt` 人工改晚

### Requirement: nextAt SHALL 与该桶已观察间隔同一量级

首训或重建后，若该叶子历史相邻发生间隔明显长于 1 分钟，该叶自己的时刻头给出的 `nextAt` MUST 与该叶子已观察节律同一量级。系统 MUST NOT 在多个叶上一律给出当前时刻之后整 60 秒。系统 MUST NOT 因时刻头爆炸而对多个已发生叶一律省略，也 MUST NOT 给出比 `lastStart` 多数个数量级的 `nextAt`。系统 MUST NOT 因共享时刻头把某一叶的 `nextAt` 推到明显偏离该叶自身节律的位置。

#### Scenario: 常规喂养间隔不再是加一分钟

- **WHEN** 该宝宝睡眠或喂养间隔多为数小时，且在线模型已完成首训或重建并推理成功
- **THEN** 对应叶的 `nextAt` MUST 明显晚于当前时刻之后 60 秒
- **AND** MUST NOT 对多个叶一律给出当前时刻之后整一分钟

#### Scenario: 重建后喂养睡眠桶重新出现

- **WHEN** 该宝宝喂养或睡眠间隔多为数小时，当前版本模型已按秒级 ML 窗重建并推理成功
- **THEN** 对应已发生叶 MUST 给出与该叶自身节律同一量级的 unix 秒 `nextAt`
- **AND** MUST NOT 只留下预约项而没有任何机器学习叶

#### Scenario: 配方奶点不得被其它叶节律拖走

- **WHEN** 配方奶相邻发生多为数小时，其它已发生叶的相邻发生明显更长，且当前版本按叶时刻头重建后推理成功
- **THEN** 配方奶 `nextAt` MUST 仍与配方奶自身已观察节律同一量级
- **AND** MUST NOT 仅因其它叶也进入混合窗就把配方奶点推到明显偏离该叶节律的位置

### Requirement: 只读状态 SHALL 返回学习健康

`trained` 为真时，只读状态 MUST 返回学习健康：间隔、用时、用量三类更新次数，最后学到的历史 id 与发生时刻，以及最近成功学习时间。间隔更新次数 MUST 为各叶时刻头样本数之和。未完成时这些数字 MAY 为 0。健康 MUST 来自当下已发布模型与只读进度，MUST NOT 依赖另存的训练流水。

#### Scenario: 已完成给出健康数字

- **WHEN** 该宝宝已有可用在线模型且查询成功
- **THEN** 响应 MUST 含三类更新次数与最后学到的历史标识
- **AND** 间隔更新次数 MUST 等于各叶时刻头样本数之和
- **AND** MUST 含最近成功学习时间

#### Scenario: 未完成不假装已学

- **WHEN** 该宝宝尚无可用在线模型
- **THEN** 学习健康 MUST NOT 表现为已经完成在线学习
