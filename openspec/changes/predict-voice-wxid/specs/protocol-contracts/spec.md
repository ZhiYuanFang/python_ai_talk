# Spec Delta

## ADDED Requirements

### Requirement: 意图请求可选 wx_id 作为语音选轨入口

`POST /v1/analyze/intent` 与 `/v1/analyze/intent/stream` MUST 接受可选 `wx_id`（过渡可双收 `wxId`）。值为正整数时，预测问答的 Go 内部 GET MUST 携带该 `wxId`。缺省、空或非正值时，内部 GET MUST NOT 带 `wxId`，并按基础轨读取。talk MUST NOT 在请求未提供正 `wx_id` 时自行补一个 wx。

#### Scenario: 正 wx_id 传给内部 GET

- **WHEN** 意图请求含正 `wx_id` 且进入预测问答
- **THEN** 对 Go 的 imminent 或 active-eta GET MUST 同时带 `deviceNo` 与该 `wxId`

#### Scenario: 缺省 wx_id 不带选轨参数

- **WHEN** 意图请求省略 `wx_id` 或值为非正
- **THEN** 对 Go 的预测内部 GET MUST 仅按 `deviceNo` 读取基础轨
