# Proposal

## Why

关推演开关曾被同步到服务端，用来从 Pro pending 拿掉关闭根。用户关推演是因为不再记录该事件；现网已按过点窗口省略停记叶，服务端不必再认本机开关。开关只影响本机卡面，与 Pro 能力无关，关推演后叫醒也不必立刻停。

## What Changes

- Flutter MUST 停止向服务端上报关闭推演根集合。本机开关、置灰、接下来 3 小时、首页 tip 与小组件过滤 MUST 仍只认本机集合。
- Go MUST 停止提供 `PUT /device/api/predict/forecast-off`，MUST 停止读写 `voice:predict:forecastoff:{deviceNo}`。写回 MUST NOT 再按关闭集合过滤 pending、延时叫醒或 Live Activity 候选。旧 Redis 关闭集 MUST NOT 继续生效。
- 关/开推演 MUST NOT 再触发 Pro 写回。Python 推理 MUST 继续对全部已发生非预约叶出点，MUST NOT 因本机开关省略。
- **BREAKING（推送）**：本机关闭推演后，只要机器学习仍给出该叶，Pro pending 与叫醒仍可含该叶，直到过点省略或该叶再次记下。
- 不改本机开关 UI，不改 12 小时过期省略，不升 `MODEL_VERSION`。不编写测试文件。不部署，除非用户明确要求。

## Capabilities

### New Capabilities

（无。关闭集合同步拆除仍归入既有 `prediction` / `protocol-contracts`。）

### Modified Capabilities

- `prediction`：写回不再按关闭推演集合过滤 pending；关推演不再触发写回。
- `protocol-contracts`：去掉关闭根上报与持久化契约；写回不再读取关闭集合。

## Impact

- 本仓：删除未再接入推理的 `prediction/forecast_off.py` 与对应 Redis 键读取。
- 兄弟仓 `go_ai_talk`：去掉上报接口、关闭集持久化、写回 pending 过滤。
- 兄弟仓 `flutter_ai_talk`：去掉进页与拨开关后的全量上报；本机开关保留。
- 主规格仍写关闭根从 pending 拿掉、以及上报持久化；本 delta 按现网叶子写回与本机开关来写。前序未归档 change 不在本变更归档。
- 需发版：Go voice、Flutter。Python 仅删残留读取时可随 `python-prediction` 发版。不升模型版本。
