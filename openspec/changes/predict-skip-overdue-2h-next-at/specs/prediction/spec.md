# Spec Delta

## ADDED Requirements

### Requirement: 过点满两小时且未超过十二小时 SHALL 改猜下一次

infer 与 deliver 成功时，非预约机器学习叶若按该叶真实上次开始算出的 `nextAt` 已早于推理当下满 2 小时（含），且尚未早于推理当下超过 12 小时，系统 MUST 视为用户不再补记该点，MUST 改猜该点之后的下一次时刻。改猜后的新 `nextAt` 若仍超时满 2 小时，MUST 继续往后猜，直到新点超时不足 2 小时或落到未来。出口 `nextAt` MUST 为改猜后的 unix 秒，且 MUST 晚于被跳过的点。系统 MUST NOT 把已放弃的过点继续当作本次出口。

#### Scenario: 超时满两小时改猜后面那一次

- **WHEN** 某已发生非预约叶按真实上次开始算出的 `nextAt` 为 11:00，当前时刻为 13:00，且该叶尚未再次记下
- **THEN** 成功响应 MUST 含该叶晚于 11:00 的下一次 `nextAt`
- **AND** MUST NOT 再把 11:00 当作本次出口

#### Scenario: 改猜后仍超时满两小时则继续往后猜

- **WHEN** 某叶原猜点与随后改猜出的点都已早于当前满 2 小时，且原猜点尚未早于当前超过 12 小时
- **THEN** 成功响应中的该叶 `nextAt` MUST 为超时不足 2 小时或仍在未来的更晚点
- **AND** MUST NOT 停在仍超时满 2 小时的中间点

#### Scenario: 刚好超时两小时也改猜

- **WHEN** 某叶原猜点恰好早于当前 2 小时，且该叶尚未再次记下
- **THEN** 成功响应 MUST 改猜该点之后的下一次时刻
- **AND** MUST NOT 继续返回该原猜点

### Requirement: 过点不足两小时 SHALL 仍返回原猜点

过点不足 2 小时的非预约机器学习叶，系统 MUST 仍返回按该叶真实上次开始算出的同一个 `nextAt`。未来 `nextAt` MUST 仍可出口。系统 MUST NOT 仅因墙钟走过猜点但未满 2 小时而改猜更晚时刻。同一叶真实上次开始与混合历史都未变时，仅墙钟从猜点前走到猜点后未满 2 小时，MUST 仍给出同一个 `nextAt`。

#### Scenario: 超时未满两小时仍拿原猜点

- **WHEN** 某叶 `nextAt` 为 11:00，当前时刻为 12:30，且该叶尚未再次记下
- **THEN** 成功响应 MUST 仍含该叶 `nextAt` 11:00
- **AND** MUST NOT 改猜更晚时刻

#### Scenario: 未来点不因本规则改猜

- **WHEN** 某叶按真实上次开始算出的 `nextAt` 仍晚于当前时刻
- **THEN** 成功响应 MUST 仍含该未来 `nextAt`
- **AND** MUST NOT 仅因本变更改猜更晚时刻

### Requirement: 原猜点超过十二小时 SHALL 继续省略

按该叶真实上次开始算出的原 `nextAt` 若已早于推理当下超过 12 小时，系统 MUST 省略该叶。系统 MUST NOT 因改猜更晚时刻而让该叶重新出口。等于当前时刻减 12 小时的原猜点 MUST NOT 仅因这道 12 小时闸省略；若该点已超时满 2 小时，MUST 按改猜规则处理。系统 MUST NOT 按上海日历日 0 点判断是否过期。

#### Scenario: 原猜点超过十二小时不再返回

- **WHEN** 某已发生非预约叶按真实上次开始算出的 `nextAt` 早于当前时刻超过 12 小时，且该叶尚未再次记下
- **THEN** infer 或 deliver 成功响应 MUST 省略该叶
- **AND** MUST NOT 改猜更晚时刻后再出口

#### Scenario: 刚好满十二小时且已超时满两小时则改猜

- **WHEN** 某叶原猜点恰好早于当前 12 小时，且该叶尚未再次记下
- **THEN** 成功响应 MUST NOT 仅因满 12 小时省略该叶
- **AND** MUST 按超时满 2 小时改猜后面那一次

### Requirement: 改猜 SHALL 保留真实上次开始且不套预约与进行中 ETA

改猜后出口 `lastStart` MUST 仍为该叶真实上次开始。系统 MUST NOT 把虚拟跳过点写入真实历史。预约约定时刻 MUST NOT 套这道改猜。进行中 `activeEtas` MUST NOT 因对应叶的下次 `nextAt` 被改猜或因原猜点超过 12 小时而被删除。

#### Scenario: 改猜后 lastStart 仍是真实上次开始

- **WHEN** 某叶因超时满 2 小时改猜出更晚 `nextAt`，且该叶真实上次开始未变
- **THEN** 该条 `lastStart` MUST 仍为真实上次开始
- **AND** MUST NOT 把被跳过的猜点写成 `lastStart`

#### Scenario: 预约不套两小时改猜

- **WHEN** 某预约根约定 `nextAt` 已早于当前满 2 小时
- **THEN** 系统 MUST NOT 仅因这道非预约改猜而去掉或改写该预约时刻

#### Scenario: 进行中 ETA 不套两小时改猜

- **WHEN** 某用时叶正在进行，且该叶下一次原猜点已早于当前满 2 小时
- **THEN** 响应中的进行中 ETA MUST 仍可给出
- **AND** MUST NOT 仅因下次原猜点超时满 2 小时而删除该 ETA

### Requirement: 原因 SHALL 对齐改猜后的出口时刻

改猜后该叶原因中的当前预计 MUST 为改猜后的 `nextAt`；有 expect 时 MUST 含对应改猜后的用量或用时。本来预计与综合因素 MUST 按同一改猜后的推理窗计算。系统 MUST NOT 仍用已放弃的过点作为当前预计。改猜失败而省略该叶时，MUST NOT 再为该叶出口原因。

#### Scenario: 改猜后原因写新的当前预计

- **WHEN** 某叶因超时满 2 小时改猜出更晚 `nextAt`，且该叶推理成功
- **THEN** 该条原因中的当前预计 MUST 等于改猜后的 `nextAt`
- **AND** MUST NOT 仍把已放弃的过点写成当前预计
