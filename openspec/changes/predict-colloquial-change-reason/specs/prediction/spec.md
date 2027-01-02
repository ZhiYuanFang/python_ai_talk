# Spec Delta

## ADDED Requirements

### Requirement: 叶子预测原因 SHALL 用白话说明变化

每条成功给出正 `nextAt` 的非预约叶 MUST 带面向用户的原因。有综合因素时，原因 MUST 写出本来预计，把最多 3 条因素合成一句，并写出调整后的当前预计。合成句 MUST 保留每条因素的钟点与事件名，MUST NOT 只罗列钟点。当前预计相对本来预计若时刻或用量用时有变，原因 MUST 说明晚了、早了，或多了、少了。没有综合因素时 MUST NOT 编造因素。系统 MUST NOT 在原因中写入中位间隔或抽掉一条后的秒差。

#### Scenario: 多条今日因素合成一句并保留钟点

- **WHEN** 某叶推理成功，且原因含不少于两条今日综合因素
- **THEN** 原因 MUST 把这些因素合成一句
- **AND** 该句 MUST 含每条因素的钟点与事件名
- **AND** MUST 含本来预计与当前预计
- **AND** MUST NOT 只列出因素钟点而不说明预测如何变化

#### Scenario: 当前预计晚于本来预计时说明晚了

- **WHEN** 某叶当前 `nextAt` 晚于本来预计时刻，且原因含综合因素
- **THEN** 原因 MUST 说明这次比本来预计晚了或往后调了
- **AND** MUST 仍写出当前预计时刻

#### Scenario: 没有综合因素时不编造因素句

- **WHEN** 某叶今日没有关联其它事件，且该叶推理成功
- **THEN** 原因 MUST NOT 编造综合因素
- **AND** MUST 仍能读出当前预计时刻

### Requirement: 进行中 ETA 原因 SHALL 用白话说明结束变化

每条带正 `expectEndAt` 的进行中 ETA MUST 带面向用户的原因。有影响记录时，原因 MUST 把最多 3 条合成一句，并保留每条钟点与事件名，再写出预计结束时刻。原因 MUST NOT 写抽掉某条，MUST NOT 写结束时刻变化多少秒。没有明显影响时 MUST NOT 编造影响记录。

#### Scenario: 进行中原因合成白话句

- **WHEN** 睡眠正在计时，系统给出正 `expectEndAt`，且 ETA 原因含不少于两条影响记录
- **THEN** 原因 MUST 把这些记录合成一句
- **AND** 该句 MUST 含每条记录的钟点与事件名
- **AND** MUST 含预计结束时刻
- **AND** MUST NOT 出现抽掉或变化多少秒

#### Scenario: 进行中无明显影响时不编造

- **WHEN** 某进行中 ETA 给出正 `expectEndAt`，且没有可列出的影响记录
- **THEN** 原因 MUST 仍能读出预计结束时刻
- **AND** MUST NOT 编造影响记录

### Requirement: 客户端预测原因 SHALL 按相对日展示白话句

选用 Pro 且展示含预测原因时，Flutter 根卡、近窗卡与 Hub 总览 MUST 展示上述白话原因。钟点 MUST 显示为相对日加时分，MUST NOT 写出年份。今天的因素钟点 MUST 写出日词。客户端 MUST NOT 再把综合因素展示成仅有钟点加事件名的罗列。

#### Scenario: 根卡原因用相对日且合成因素句

- **WHEN** 当前选用 Pro，某根卡原因含综合因素，用户看到该卡原因
- **THEN** 原因 MUST 为白话句
- **AND** 因素钟点 MUST 用相对日加时分
- **AND** MUST NOT 写出年份
- **AND** MUST NOT 只显示 `10:00 辅食` 这种罗列

#### Scenario: 近窗进行中原因也是白话

- **WHEN** 当前选用 Pro，近窗卡展示进行中 ETA 原因
- **THEN** 该原因 MUST 为白话句
- **AND** MUST NOT 出现抽掉或变化多少秒
