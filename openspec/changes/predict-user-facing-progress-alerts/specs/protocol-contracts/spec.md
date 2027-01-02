# Spec Delta

## ADDED Requirements

### Requirement: prediction 进度告警用户数字内部契约

非预约 CUD 成功时，每条进度告警 MUST 仍含 `level`、`eventId`、`code`、`message`、`judgedAt`，并 MUST 能解析出指标种类、今天值、往常值和单位。`message` MUST 含今天实际值与往常大概值。旧客户端忽略新字段时，原有告警列表读取 MUST 仍可用。Python MUST NOT 因返回这些告警字段而写 Pro Redis。

#### Scenario: CUD 成功可解析告警数字字段

- **WHEN** 非预约 CUD 后 deliver 成功且返回进度告警
- **THEN** 每条 MUST 能解析出 `eventId`、`code`、`message` 与 `judgedAt`
- **AND** MUST 能解析出指标种类、今天值、往常值和单位
- **AND** `message` MUST 含今天实际值与往常大概值

#### Scenario: 旧客户端仍可读原告警列表

- **WHEN** 客户端只读取 `level`、`eventId`、`code`、`message` 与 `judgedAt`
- **THEN** 告警列表 MUST 仍可解析
- **AND** MUST NOT 因缺少新字段而无法读取原告警

### Requirement: Go 展示进度告警用户数字契约

Go 写回 MUST 把 Python 给出的进度告警指标种类、今天值、往常值和单位写入展示。快照与 Hub 总览 MUST 能读到这些字段。Hub MAY 继续展示 `code`。客户端展示 MUST NOT 被要求依赖 `code`。非 CUD 写回 MUST 保留上一份告警及其数字字段。

#### Scenario: CUD 写回后展示含告警数字

- **WHEN** 非预约 CUD 后 Python 给出带数字字段的进度告警，随后 Pro 写回成功
- **THEN** 展示 `alerts` MUST 含这些告警及指标种类、今天值、往常值和单位
- **AND** 快照 MUST 能读到这些字段

#### Scenario: 刷新写回保留上一份告警数字

- **WHEN** 已选用 Pro 的快照刷新写回成功，且本次不是非预约 CUD
- **THEN** 展示 `alerts` MUST 仍为写回前的上一份告警
- **AND** MUST 仍能读到上一份的今天值与往常值
