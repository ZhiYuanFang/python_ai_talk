# Proposal

## Why

双轨预测已经按请求里的 `wxId` 选轨：有正值就读该 wx 当前选用，没有就读基础轨。App 文本意图能带上登录 wx，但小智和 Flutter 预测语音进 intent 时常常没有这个人，选用 Pro 的账号在语音里仍听到基础轨。身份必须由调用方送进 talk，talk 自己不能猜、也不能按权益改轨。

## What Changes

- 意图分析请求继续接受可选正 `wx_id`/`wxId`。有正值时，预测问答 MUST 把该值传给 Go 内部 imminent / active-eta GET。
- 无 `wx_id` 时 MUST 继续读基础轨。talk MUST NOT 按 `deviceNo` 反查 wx，MUST NOT 仅因 Pro 权益改读 Pro 轨。
- 确认续聊 MUST 使用当次请求的 `wx_id`。pending 不保存选轨身份。
- 本仓不负责小智握手或 Flutter Bearer；只锁定「调用方把人送进来之后」的消费契约。小智绑定 wx 与 Flutter 登录 wx 的注入在兄弟仓 `predict-voice-wxid`。

跨仓同名变更：`go_ai_talk` / `flutter_ai_talk` 的 `predict-voice-wxid`。发版顺序：先 Go 能把 wx 送进 intent，再 Flutter 语音带 Bearer，talk 保持现有传参。归档顺序：先归档已完成的 `predict-pro-ml-rail`、`predict-pro-bucket-ml`，再归档本变更。

## Capabilities

### New Capabilities

（无。）

### Modified Capabilities

- `prediction`：语音来源的预测问答在请求带正 `wxId` 时按该 wx 选用读 Go；无 `wxId` 仍基础轨；talk 不发明身份。
- `protocol-contracts`：意图请求的可选 `wx_id` 成为语音选轨入口；缺省或非正则内部 GET 不带该参数。

## Impact

- `app/api/routes/intent.py`、`app/feeding/schemas/intent.py`、`app/feeding/graphs/nodes/speak_predict.py`、`app/shared/http_client.py`：核对有正 `wx_id` 时传给 Go，缺省走基础轨。
- 依赖 Go 把小智绑定 wx 与 App 登录 wx 写入 intent 请求。本仓不改 Flutter、不写 Redis。
