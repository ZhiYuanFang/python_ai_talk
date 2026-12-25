# Spec Delta

## ADDED Requirements

### Requirement: 语音来源预测问答 MUST 消费请求中的 wxId

当意图请求来自语音对话且带正 `wx_id`/`wxId` 时，预测问答 MUST 把该值传给 Go 内部 imminent 与 active-eta GET，由该 wx 当前已存选用决定基础轨或 Pro 轨。系统 MUST NOT 按 `deviceNo` 反查 wx。系统 MUST NOT 仅因该 wx 持有 Pro 权益就改读 Pro 轨。请求无正 `wxId` 时 MUST 读基础轨。确认续聊 MUST 使用当次请求的 `wxId`，MUST NOT 依赖 pending 里保存的选轨身份。

#### Scenario: 语音请求带正 wxId 读该 wx 选用轨

- **WHEN** 语音来源的预测问答请求带正 `wxId`，Go 因该 wx 当前选用返回对应轨的 `nextAt`
- **THEN** 播报 MUST 使用该轨锚点
- **AND** MUST NOT 改读另一轨同一事件的时刻

#### Scenario: 语音请求无 wxId 读基础轨

- **WHEN** 语音来源的预测问答请求未带正 `wxId`
- **THEN** talk MUST 按无 `wxId` 读取基础轨
- **AND** MUST NOT 用 `deviceNo` 反查某个绑定 wx 来选轨

#### Scenario: 确认续聊使用当次 wxId

- **WHEN** 上一轮预测问答进入确认，本轮确认请求带正 `wxId`
- **THEN** 确认后的预测播报 MUST 使用本轮请求的 `wxId` 向 Go 取数
