# Spec Delta

## ADDED Requirements

### Requirement: Pro 叶子推断 SHALL 给出抽掉一条再推理的预测原因

每条成功给出正 `nextAt` 的非预约叶子 MUST 带预测原因。原因 MUST 含该叶往常规律、影响事件与本次结论。往常规律 MUST 含该叶已观察间隔，有用量或用时观察时 MUST 含对应已观察量。影响事件 MUST 按当次推理特征窗逐条抽掉该混合记录后重推，用重推结果与本次完整结果的差值认定。用户侧影响列表 MUST 只保留变化最大的 3 条。本次结论 MUST 含该叶 `nextAt`，有 expect 时 MUST 含该次用量或用时。系统 MUST NOT 用中位数改写 `nextAt` 或 expect，MUST NOT 用 LLM 编造原因。

#### Scenario: 叶子原因含往常影响与结论

- **WHEN** 睡眠叶推理成功并给出正 `nextAt` 与用时 expect
- **THEN** 该条原因 MUST 含该叶已观察间隔与已观察用时
- **AND** MUST 含最多 3 条带差值的影响事件
- **AND** 本次结论 MUST 含该 `nextAt` 与该用时

#### Scenario: 抽掉一条后按差值取前三

- **WHEN** 特征窗内多于 3 条混合记录，且分别抽掉后该叶 `nextAt` 或 expect 的变化大小不同
- **THEN** 影响列表 MUST 只含变化最大的 3 条
- **AND** 每条 MUST 能读到被抽掉记录的身份与对应差值
- **AND** MUST NOT 把未进入前三的记录当作本次用户侧影响事件

#### Scenario: 配方奶原因含用量结论

- **WHEN** 配方奶叶推理成功并给出正 `nextAt` 与用量 expect
- **THEN** 往常规律 MUST 含该叶已观察用量
- **AND** 本次结论 MUST 含该 `nextAt` 与该用量

### Requirement: 进行中 ETA SHALL 给出抽掉一条再推理的结束原因

每条带正 `expectEndAt` 的进行中 ETA MUST 带预测原因。原因 MUST 含该叶往常已观察用时、最多 3 条抽掉一条再推理得到的影响事件，以及本次预计结束时刻。影响排序 MUST 按抽掉后 `expectEndAt` 或预计用时的变化大小。系统 MUST NOT 因补原因而改用该叶上次开始替代当前墙钟去估进行中用时。

#### Scenario: 进行中睡眠给出结束原因

- **WHEN** 睡眠正在计时且系统给出正 `expectEndAt`
- **THEN** 该 ETA 原因 MUST 含该叶已观察用时
- **AND** MUST 含最多 3 条影响事件
- **AND** 本次结论 MUST 含该 `expectEndAt`

### Requirement: Hub 总览与 Pro 卡 SHALL 展示预测原因

Hub 设备预测总览读取到的每条 Pro 叶子预测与每条进行中 ETA，MUST 能展示该条原因的往常规律、最多 3 条影响事件和本次结论。Flutter Pro 预测卡 MUST 展示同一份原因。基础轨本地预测、预约约定时刻与语音播报 MUST NOT 因本要求改写。展示 MUST NOT 把往常间隔中位说成该次 `nextAt` 的计算式。

#### Scenario: Hub 展开可见睡眠原因

- **WHEN** 运维打开某宝宝 Hub 预测总览，且 Pro 展示含睡眠叶正 `nextAt` 与原因
- **THEN** 总览 MUST 能看到该叶往常规律、最多 3 条影响事件与本次 `nextAt` 及用时或用量
- **AND** MUST NOT 只显示时刻与 expect 数字而没有原因

#### Scenario: Pro 卡展示同一份原因

- **WHEN** 已选用 Pro 的客户端展示某叶预测卡，且展示快照该叶带原因
- **THEN** 该卡 MUST 能看到往常规律、最多 3 条影响事件与本次结论
- **AND** MUST NOT 改用基础轨本地算法另算一套原因
