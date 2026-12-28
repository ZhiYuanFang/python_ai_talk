# Spec Delta

## ADDED Requirements

### Requirement: prediction 只读状态内部契约

Go 调用 prediction 只读状态 MUST 携带 `deviceNo` 与内部密钥。成功响应 MUST 含 `trained`、`reason`、`trainedAt`、`version`，并 MUST 含门槛进度、学习健康与中文 `message`。进度 MUST 能区分当前条数已知与未知。健康 MUST 至少能读出三类学习头更新次数与最后学到的历史标识。Go MUST NOT 用 train 或 infer 探活。

#### Scenario: 状态成功可解析进度与中文

- **WHEN** Go 携带内部密钥查询某宝宝只读状态且 HTTP 成功
- **THEN** 响应 MUST 能解析出 `trained`、门槛进度与中文 `message`
- **AND** `trained` 为真时 MUST 能解析出学习健康字段

#### Scenario: 旧字段保持兼容

- **WHEN** 调用方只读取 `trained`、`reason`、`trainedAt`、`version`
- **THEN** 这些字段 MUST 仍存在且语义与既有只读状态一致
- **AND** 新增字段 MUST NOT 要求调用方先升级才能判断是否已有可用模型

#### Scenario: 进度未知不得当 0 条

- **WHEN** 只读状态因拉历史失败而无法计数
- **THEN** 契约 MUST 能区分「未知」与「0 条」
- **AND** `message` MUST 为中文并说明进度暂时查不到
