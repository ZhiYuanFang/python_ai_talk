# Spec Delta

## ADDED Requirements

### Requirement: prediction 过期十二小时叶子省略内部契约

infer 与 deliver 成功时，非预约叶若 `nextAt` 早于当前时刻超过 12 小时，成功响应 MUST 省略该叶。过点未满 12 小时或仍在未来的 unix 秒 `nextAt` MUST 仍可解析。Python MUST NOT 因返回或省略这些叶子而写 Pro Redis。调用方 MUST 仍能读取未过期叶的 `eventId`、`nextAt` 与 `lastStart`。

#### Scenario: 成功响应不含过期超过十二小时的叶

- **WHEN** infer 或 deliver 成功，且某非预约叶 `nextAt` 早于当前超过 12 小时
- **THEN** 成功响应 MUST NOT 再含该叶
- **AND** 未过期叶的 `nextAt` MUST 仍为 unix 秒

#### Scenario: 过点未满十二小时仍可解析

- **WHEN** infer 或 deliver 成功，且某叶 `nextAt` 已早于当前但未满 12 小时
- **THEN** 该条 MUST 仍能解析出该 `nextAt` 与 `lastStart`

### Requirement: Go 写回 SHALL 拿掉过期超过十二小时的叶

Go 写回 Pro 展示与 pending 时，Python 未给出的非预约叶 MUST 省略，MUST NOT 因上一份展示仍有该叶而留下过期超过 12 小时的 `nextAt`。Python 给出过点未满 12 小时的 unix 秒 `nextAt` 时，写回 MUST 仍采用该点。预约与 `activeEtas.expectEndAt` MUST NOT 套这道省略。写回成功后 Hub 总览 MUST 能读到省略后的展示。

#### Scenario: 写回后展示不再含过期超过十二小时的叶

- **WHEN** Python 因过点超过 12 小时省略某非预约叶，随后 Pro 写回成功
- **THEN** 展示 `events` 与 pending MUST NOT 再含该叶
- **AND** Hub 总览 MUST NOT 再读出该叶过期 `nextAt`

#### Scenario: 过点未满十二小时写回仍保留

- **WHEN** Python 给出某叶已过点但未满 12 小时的 unix 秒 `nextAt`，随后写回成功
- **THEN** 展示与 pending MUST 仍含该叶该 `nextAt`
- **AND** MUST NOT 仅因过点改用更晚时刻或省略该叶
