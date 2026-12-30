# Spec Delta

## ADDED Requirements

### Requirement: 预估用量 SHALL 精确到个位数整数

Pro 推理、基础轨近 7 日算法与用量问答给出的预估用量 MUST 四舍五入为整数，MUST NOT 带小数。`120.4` MUST 收成 `120`，`120.5` MUST 收成 `121`。收成后 MUST 仍为正；不再为正时 MUST 视为没有用量把握，MUST NOT 带 `expectKind=amount`。该规则 MUST NOT 改变历史实记用量、用时秒或时刻。与已观察用量同一量级、MUST NOT 给出个位数用量的既有约束仍有效。

#### Scenario: Pro 用量头小数收成整数

- **WHEN** 配方奶作为胜出子推理成功且用量有把握，用量头给出 `120.4`
- **THEN** 该条正 `expectAmount` MUST 为 `120`
- **AND** MUST 仍含 `expectKind=amount`

#### Scenario: 半档向上收成整数

- **WHEN** 用量头或基础轨预计用量为 `120.5` 且收成后仍为正
- **THEN** 对外预估用量 MUST 为 `121`

#### Scenario: 收成后不再为正则省略用量格

- **WHEN** 用量头给出正数，但四舍五入后不再为正
- **THEN** 该条 MUST NOT 带 `expectKind=amount` 或正 `expectAmount`
- **AND** MUST NOT 用 `0` 充数

#### Scenario: 基础轨预计用量也是整数

- **WHEN** 基础轨近 7 日算法样本够预计用量，且中位数为小数
- **THEN** 工具结果中的预计用量 MUST 为四舍五入后的正整数

#### Scenario: 用量问答只念整数

- **WHEN** 用户问下一次配方奶要多少，且本轮格子或基础轨预计用量为 `120.4`
- **THEN** 对外回答 MUST 依据整数 `120`
- **AND** MUST NOT 念出小数

#### Scenario: 历史实记用量保持原值

- **WHEN** 用户记下配方奶用量 `120.5` 后触发预测
- **THEN** 该条历史实记用量 MUST 仍为 `120.5`
- **AND** 仅预估用量 MUST 按整数出口

### Requirement: 展示推送读到旧小数用量 SHALL 收成整数

写回后的 Pro 展示、pending、到点叫醒，以及 Flutter 预测卡与准确率标签，MUST 只使用整数预估用量，MUST NOT 再显示 1 位小数。读到尚未重算的旧小数用量时，MUST 按同一四舍五入规则收成整数再展示或播报。收成后不再为正时 MUST 视为该格没有预估用量。本轮格子因此缺少用量时，MUST 仍按既有规则改走近 7 日算法，MUST NOT 用用时格代替。

#### Scenario: 卡面不再留一位小数

- **WHEN** Pro 或基础轨预测卡展示正预估用量 `120.4`
- **THEN** 卡面 MUST 显示 `120`
- **AND** MUST NOT 显示 `120.4`

#### Scenario: 到点叫醒念整数用量

- **WHEN** 到点叫醒条目含正预估用量 `120.5`
- **THEN** 叫醒文案 MUST 使用 `121`
- **AND** MUST NOT 带小数

#### Scenario: 旧 Redis 小数读侧收成整数

- **WHEN** 展示或问答读到尚未重算的正 `expectAmount` `120.4`
- **THEN** 展示或播报 MUST 使用 `120`
- **AND** MUST NOT 把小数原样交给用户

#### Scenario: 旧小数收成零后用量格缺失

- **WHEN** 用户问下一次要多少，匹配条目上的用量四舍五入后不再为正
- **THEN** 系统 MUST 视为该格没有预计用量
- **AND** MUST 按既有缺格规则处理，MUST NOT 改念用时
