# Spec Delta

## ADDED Requirements

### Requirement: 预估用量契约 SHALL 为整数

infer 与 deliver 成功 JSON 中出现的正 `expectAmount` MUST 为整数，JSON 类型 MUST 仍为 number。Go 写入 Pro pending、展示快照或叫醒的正 `expectAmount` MUST 同样为整数。读到旧小数时，写回或对外 GET MUST 先按四舍五入收成整数；收成后不再为正时 MUST 省略用量格。本约束 MUST NOT 改写历史实记 `eventNumber`。

#### Scenario: 成功推理用量为整数

- **WHEN** infer 或 deliver 成功且某条带 `expectKind=amount` 与正 `expectAmount`
- **THEN** 该 `expectAmount` MUST 为整数
- **AND** MUST NOT 为带小数的 number

#### Scenario: 写回后展示用量为整数

- **WHEN** Python 给出正用量 expect 且 Go 写回成功
- **THEN** 展示与 pending 中的 `expectAmount` MUST 为整数

#### Scenario: 旧小数写回前收成整数

- **WHEN** 上一份展示或新 JSON 含正小数 `expectAmount` `120.4`，随后写回成功
- **THEN** 新展示、pending 与叫醒中的该值 MUST 为 `120`
- **AND** MUST NOT 继续保存小数
