# Spec Delta

## ADDED Requirements

### Requirement: prediction deliver 内部契约

Go 调用 `POST /v1/internal/deliver` MUST 携带 `deviceNo` 与内部密钥。请求 MAY 含 `mutation`（create|update|delete|ensure|switch）、`createdNonAppointment` 与正 `wxId`。无密钥 MUST 拒绝。成功写回后若带正 `wxId`，prediction MUST 再调 voice after-write，且该调用 MUST NOT 要求 prediction 自己写 Go 业务库。

#### Scenario: 切轨送达带 wxId

- **WHEN** Go 因切到 Pro 且结果为空通知 deliver 并带正 `wxId`
- **THEN** prediction MUST 在写回成功后通知 voice after-write
- **AND** MUST NOT 自行对用户扇出临近提醒
