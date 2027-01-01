# Spec Delta

## ADDED Requirements

### Requirement: 本来预计 SHALL 为同一模型只看当前叶自身

每条成功给出正 `nextAt` 的非预约叶 MUST 带原因。本来预计 MUST 使用该叶当前同一套时刻头、用量头与用时头，推理时只留该叶自己的记录。查询锚 MUST 仍为该叶上次开始。系统 MUST NOT 另训只看自身的对照头。出口 `nextAt` 与 expect MUST 仍为该叶自身加影响名单后的综合结果。只看自身给不出合法时刻时，综合出口 MUST 仍保留，本来预计 MUST 暂缺且 MUST NOT 编造。

#### Scenario: 有其它可见事件时本来预计只看自身

- **WHEN** 某叶影响名单非空，当次综合推理用到了其它可见事件，且该叶综合推理成功
- **THEN** 该条原因中的本来预计 MUST 来自只留该叶自身记录的再推理
- **AND** 当前 `nextAt` MUST 仍为综合推理给出的时刻
- **AND** MUST NOT 再把截至该叶上次开始的混合窗当作本来预计

#### Scenario: 空名单时本来预计等于当前预计

- **WHEN** 某已发生非预约叶的 `influenceEventIds` 为空，且该叶推理成功
- **THEN** 该条原因中的本来预计时刻 MUST 等于当前 `nextAt`
- **AND** MUST NOT 编造综合因素

#### Scenario: 只看自身给不出点时综合出口仍保留

- **WHEN** 某叶综合推理给出合法 `nextAt`，但只留该叶自身记录后给不出晚于其 `lastStart` 的合法时刻
- **THEN** 该叶综合 `nextAt` MUST 仍出口
- **AND** 本来预计 MUST 暂缺
- **AND** MUST NOT 编造本来预计时刻

#### Scenario: 本来预计带上只看自身的用量或用时

- **WHEN** 某叶综合结果带用量或用时，且只看自身再推理也给出对应 expect
- **THEN** 本来预计 MUST 含该次只看自身的用量或用时
- **AND** 当前 expect MUST 仍为综合推理给出的值

### Requirement: 有参考其它事件时原因 SHALL 说明综合因素

当次综合推理实际用到其它可见事件时，原因 MUST 列出这些综合因素，最多 3 条。综合因素 MUST 只从该叶影响名单内、且已进入当次综合特征的其它记录中选取，MUST 可含该叶上次开始之前的记录。系统 MUST NOT 把名单外事件写成综合因素。空名单或当次没有其它可见事件时 MUST NOT 编造综合因素。原因 MUST 能读出本来预计、综合因素与当前综合结果。

#### Scenario: 上次开始前的其它可见事件仍可成为综合因素

- **WHEN** 某叶上次开始之后没有其它记录，但当次综合特征仍含该叶上次开始之前的其它可见事件，且综合推理成功
- **THEN** 原因 MUST 能列出这些综合因素中的记录
- **AND** MUST NOT 仅因上次开始后没有其它记录就写成没有综合因素

#### Scenario: 名单外事件不得写成综合因素

- **WHEN** 配方奶影响名单不含睡眠，当次窗内有睡眠记录，且配方奶综合推理成功
- **THEN** 配方奶原因中的综合因素 MUST NOT 含该睡眠记录

#### Scenario: 综合因素最多 3 条

- **WHEN** 某叶当次综合特征含超过 3 条其它可见记录，且综合推理成功
- **THEN** 原因中的综合因素 MUST NOT 超过 3 条
- **AND** MUST 优先保留对当前时刻或用量用时推动更大的记录

### Requirement: Hub 与 Flutter SHALL 按只看自身的本来预计展示原因

Hub 设备预测总览与 Flutter Pro 卡 MUST 把原因中的本来预计展示为只看该叶自身的预计。有综合因素时 MUST 展示这些因素，MUST NOT 再写成「上次开始后没有其它记录」来否定上次开始前的综合因素。本来预计暂缺时 MUST 标明暂无，MUST NOT 用当前综合预计冒充本来预计。

#### Scenario: 总览展示只看自身的本来预计

- **WHEN** Hub 总览展开一条已带原因的 Pro 叶，且本来预计时刻为正
- **THEN** 展开内容 MUST 能读出该本来预计时刻
- **AND** 有综合因素时 MUST 能读出这些因素
- **AND** 当前综合 `nextAt` MUST 仍可读取

#### Scenario: 本来预计暂缺不拿当前点顶替

- **WHEN** 某叶原因中本来预计暂缺，且当前综合 `nextAt` 为正
- **THEN** Hub 与 Flutter MUST 标明本来预计暂无
- **AND** MUST NOT 把当前综合 `nextAt` 写成本来预计
