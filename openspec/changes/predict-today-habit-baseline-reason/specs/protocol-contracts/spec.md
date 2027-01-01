# Spec Delta

## ADDED Requirements

### Requirement: prediction 本来预计与今日综合因素内部契约

infer 与 deliver 成功时，每条带正 `nextAt` 的非预约叶 MUST 含原因对象。本来预计 MUST 为同一模型保留该叶自身记录与今日之前关联其它事件后的再推理结果；有合法时刻时 MUST 含该时刻，有 expect 时 MUST 含习惯窗的用量或用时。当前 `nextAt` MUST 仍为综合推理结果。综合因素 MUST 最多 3 条，每条 MUST 含该记录身份与开始时刻，且 MUST 为今日关联其它事件。习惯窗给不出合法时刻时，本来预计时刻 MUST 可缺，MUST NOT 用当前综合 `nextAt` 填入。原因 MUST NOT 要求携带中位间隔。Python MUST NOT 因返回原因而写 Pro Redis。

#### Scenario: 成功叶子可解析含习惯的本来预计

- **WHEN** infer 或 deliver 成功且某非预约叶带正 `nextAt`，且习惯窗再推理给出合法时刻
- **THEN** 该条 MUST 能解析出本来预计时刻与当前综合 `nextAt`
- **AND** 综合因素若存在 MUST 不超过 3 条，且 MUST 为今日关联其它事件
- **AND** MUST NOT 要求原因含中位间隔

#### Scenario: 习惯窗失败时本来预计时刻可缺

- **WHEN** infer 或 deliver 成功且某叶带正综合 `nextAt`，但习惯窗给不出合法时刻
- **THEN** 该条 MUST 仍能解析出当前综合 `nextAt`
- **AND** 本来预计时刻 MUST 可缺
- **AND** MUST NOT 把当前综合 `nextAt` 写成该条本来预计时刻

### Requirement: Go 展示与 Hub 总览今日习惯本来预计契约

Go 写回 Pro 展示时，MUST 把 Python 给出的叶子原因写入展示 `events`，MUST 保留本来预计与综合因素字段。Hub 设备预测总览 MUST 返回这些展示原因。pending 叫醒项 MUST NOT 要求携带原因。旧客户端忽略原因字段时，原有 `nextAt` 与 expect 读取 MUST 仍可用。

#### Scenario: 写回后展示含习惯本来预计与今日综合因素

- **WHEN** Python 给出带本来预计与今日综合因素的叶子原因，随后 Pro 写回成功
- **THEN** 展示 `events` MUST 含该原因
- **AND** Hub 总览 MUST 能读出本来预计时刻与不超过 3 条今日综合因素

#### Scenario: 旧客户端仍可读叶子时刻

- **WHEN** 调用方只读取既有叶子 `eventId`、`nextAt` 与 `lastStart`
- **THEN** 这些字段 MUST 仍存在且语义与既有叶子出口一致
- **AND** MUST NOT 因原因口径变化而要求调用方先升级才能读取 `nextAt`
