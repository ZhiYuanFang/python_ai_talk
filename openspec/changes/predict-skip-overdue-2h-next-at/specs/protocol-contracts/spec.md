# Spec Delta

## ADDED Requirements

### Requirement: prediction 过点满两小时改猜内部契约

infer 与 deliver 成功时，非预约叶若按真实上次开始算出的原 `nextAt` 已早于当前满 2 小时（含），且尚未早于当前超过 12 小时，成功响应 MUST 给出该点之后改猜得到的 unix 秒 `nextAt`。过点不足 2 小时的原猜点 MUST 仍可解析。原猜点早于当前超过 12 小时的叶 MUST 省略。`lastStart` MUST 仍为真实上次开始。Python MUST NOT 因返回或省略这些叶子而写 Pro Redis。

#### Scenario: 成功响应给出改猜后的时刻

- **WHEN** infer 或 deliver 成功，且某非预约叶原猜点已早于当前满 2 小时但未超过 12 小时
- **THEN** 该条 MUST 能解析出晚于原猜点的 unix 秒 `nextAt`
- **AND** `lastStart` MUST 仍为真实上次开始
- **AND** MUST NOT 再解析出已放弃的原猜点作为本次 `nextAt`

#### Scenario: 过点不足两小时仍可解析原猜点

- **WHEN** infer 或 deliver 成功，且某叶原猜点已早于当前但未满 2 小时
- **THEN** 该条 MUST 仍能解析出该原 `nextAt` 与真实 `lastStart`

#### Scenario: 原猜点超过十二小时成功响应不含该叶

- **WHEN** infer 或 deliver 成功，且某非预约叶原猜点早于当前超过 12 小时
- **THEN** 成功响应 MUST NOT 再含该叶

### Requirement: Go 写回 SHALL 采用改猜时刻并继续拿掉超过十二小时的叶

Go 写回 Pro 展示与 pending 时，MUST 采用 Python 本次给出的叶子 `nextAt`，包括因超时满 2 小时改猜后的更晚点。Python 未给出的非预约叶 MUST 省略，MUST NOT 因上一份展示仍有该叶而留下原猜点已超过 12 小时的项。Python 给出过点不足 2 小时的 unix 秒原猜点时，写回 MUST 仍采用该点。预约与 `activeEtas.expectEndAt` MUST NOT 套这道改猜或省略。写回成功后 Hub 总览 MUST 能读到改猜后的展示。

#### Scenario: 写回后展示采用改猜后的时刻

- **WHEN** Python 因超时满 2 小时给出某叶更晚的 unix 秒 `nextAt`，随后 Pro 写回成功
- **THEN** 展示与 pending MUST 含该叶该更晚 `nextAt`
- **AND** MUST NOT 继续留下已放弃的原猜点
- **AND** Hub 总览 MUST 能读出该更晚 `nextAt`

#### Scenario: 写回后展示不再含原猜点超过十二小时的叶

- **WHEN** Python 因原猜点超过 12 小时省略某非预约叶，随后 Pro 写回成功
- **THEN** 展示 `events` 与 pending MUST NOT 再含该叶
- **AND** Hub 总览 MUST NOT 再读出该叶过期原猜点

#### Scenario: 过点不足两小时写回仍保留原猜点

- **WHEN** Python 给出某叶已过点但未满 2 小时的 unix 秒原猜点，随后写回成功
- **THEN** 展示与 pending MUST 仍含该叶该 `nextAt`
- **AND** MUST NOT 仅因过点改用更晚时刻或省略该叶
