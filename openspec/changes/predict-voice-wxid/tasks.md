# Tasks

## 1. 意图入口消费 wx_id

- [x] 1.1 核对 `app/api/routes/intent.py` 与 `app/feeding/schemas/intent.py`：流式与非流式都把正 `wx_id`/`wxId` 写入本轮状态；缺省或非正则视为无身份。用一次带正 `wx_id` 与一次省略该字段的请求日志确认两种入口
- [x] 1.2 核对 `speak_predict` 与内部 GET：有正 `wx_id` 时 imminent / active-eta 请求带该参数；无正值时只带 `deviceNo`。对照一次预测问答日志，确认未按 `deviceNo` 反查 wx，也未按 Pro 权益自行改轨
- [x] 1.3 核对确认续聊：pending 不保存选轨身份，确认轮使用当次请求 `wx_id`。用一次需确认的预测问答确认后播报仍带该 `wx_id`

## 2. 部署核对

- [x] 2.1 列出本仓进程：若本变更只做核对且代码已满足契约，可不必重部署 `python-ai-talk`；若补了传参缺口，则 MUST 重部署 `python-ai-talk`。`python-prediction` 不必因本变更重部署

## Workflow follow-up

- 依赖 Go 先把小智绑定 wx 与 App 登录 wx 写入 intent 请求。
- 先归档 `predict-pro-ml-rail`、`predict-pro-bucket-ml`，再归档本变更。
