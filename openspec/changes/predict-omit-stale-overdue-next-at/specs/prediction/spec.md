# Spec Delta

## ADDED Requirements

### Requirement: 过点超过十二小时的非预约叶 SHALL 省略预计

infer 与 deliver 成功时，非预约机器学习叶若 `nextAt` 早于推理当下超过 12 小时，系统 MUST 省略该叶。过点未满 12 小时的 `nextAt` MUST 仍可出口。未来 `nextAt` MUST 仍可出口，MUST NOT 再加 12 小时上限。系统 MUST NOT 按上海日历日 0 点判断是否过期。系统 MUST NOT 仅因该叶 `lastStart` 已早于当前超过 12 小时、但 `nextAt` 仍未过期超过 12 小时而省略该叶。

#### Scenario: 过点超过十二小时不再返回

- **WHEN** 某已发生非预约叶按上次开始算出的 `nextAt` 早于当前时刻超过 12 小时，且该叶尚未再次记下
- **THEN** infer 或 deliver 成功响应 MUST 省略该叶
- **AND** MUST NOT 改猜更晚时刻后再出口

#### Scenario: 过点未满十二小时仍返回原猜点

- **WHEN** 某叶 `nextAt` 为昨日 23:18，当前时刻为次日 00:10，且该叶尚未再次记下
- **THEN** 成功响应 MUST 仍含该叶 `nextAt` 23:18
- **AND** MUST NOT 仅因该点已过日历日 0 点而省略该叶

#### Scenario: 未来点不因超过十二小时而省略

- **WHEN** 某叶 `nextAt` 晚于当前时刻超过 12 小时，且该点仍晚于该叶 `lastStart`
- **THEN** 成功响应 MUST 仍含该叶
- **AND** MUST NOT 仅因该点距当前超过 12 小时而省略

#### Scenario: 很久未记但猜到未来仍返回

- **WHEN** 某叶 `lastStart` 已早于当前超过 12 小时，但该叶 `nextAt` 仍晚于当前时刻
- **THEN** 成功响应 MUST 仍含该叶
- **AND** MUST NOT 仅因很久没有该叶新记录而省略

### Requirement: 过期省略 SHALL 不改查询锚且不套预约与进行中 ETA

时刻推理查询锚 MUST 仍为该叶上次开始。过点未满 12 小时时，系统 MUST 继续给出按该上次开始算出的同一个 `nextAt`。预约约定时刻 MUST NOT 套这道 12 小时过期省略。进行中 `activeEtas` MUST NOT 因对应叶的下次 `nextAt` 过期超过 12 小时而被这道闸删除。

#### Scenario: 过点未满十二小时不改猜

- **WHEN** 某叶上次开始与混合历史都未变，仅墙钟从猜点前走到猜点后未满 12 小时，且再次推理
- **THEN** 该叶 `nextAt` MUST 仍为原来按上次开始算出的时刻
- **AND** MUST NOT 改用当前时刻作为查询锚

#### Scenario: 预约不套过期省略

- **WHEN** 某预约根约定 `nextAt` 早于当前时刻超过 12 小时
- **THEN** 系统 MUST NOT 仅因这道非预约过期省略而去掉该预约时刻

#### Scenario: 进行中 ETA 不套过期省略

- **WHEN** 某用时叶正在进行，且该叶下一次 `nextAt` 已早于当前超过 12 小时
- **THEN** 响应中的进行中 ETA MUST 仍可给出
- **AND** MUST NOT 仅因下次 `nextAt` 过期超过 12 小时而删除该 ETA
