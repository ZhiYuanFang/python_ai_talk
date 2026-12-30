# Proposal

## Why

规格已经要求时刻头直接学习下一次完整时刻，但当前训练仍只在叶子上次发生那一瞬取样，标签等于两次发生间隔；推理却用当前时刻当查询锚，再把模型输出加到现在。结果是 Pro 时刻会随墙钟往后滑，表现不如 Flutter 基础轨亲和算法。同时 Python 出口、Go 缓存和 pending 每个根只留胜出叶，问另一片叶子时缓存里没有它自己的结果，智能体无法按事件回答。用户要求把直接猜时刻补完整、样本不要用间隔，并学基础版把每个事件的预测写入 Go；显示侧仍按根收口、跟胜出叶展示；智能体按 Go 缓存回答每个事件。

## What Changes

- 时刻头样本 MUST 学「从该查询时刻看出去，下一次真实发生在哪一刻」。标签 MUST 为下一次真实 `startTime` 相对查询锚的剩余时间，MUST NOT 再用两次发生间隔当样本。查询锚 MUST 包含该叶上次发生之后的时刻；推理继续用当前时刻，出口还原 unix 秒 `nextAt`。`MODEL_VERSION` 升到 10，version 9 及更早文件作废并按近窗重建。
- **BREAKING（Pro 缓存粒度）**：Python 预测 JSON、Go 写回后的展示与 pending MUST 按已发生且能给出未来时刻的非预约事件各给一条。有子时每个这样的叶子各一条，`eventId`/`title`/`lastStart`/`nextAt`/expect 属于该叶，MUST 显式带 `rootEventId`。无子的根用自己。系统 MUST NOT 再在 Python 出口或 Go 写回时按根只留胜出叶。
- Go 1 小时裁定、漏记点 MUST 按叶子 `eventId` 分条进行。该叶真记下后只作废这一叶旧猜。关推演仍按根：关闭某根后 pending MUST 去掉该根下全部叶子。展示可保留这些叶已算出的结果。
- Flutter Pro 预测页 MUST 仍按根一张卡。卡面 MUST 在该根缓存条里取 `nextAt` 最早的叶子，标题、上次发生、logo/色与 expect 跟这片叶子。分组与关推演开关仍按根。
- 智能体预测问答 MUST 按 Go 缓存匹配所问事件：问叶子命中该叶自己的条目，问根命中该根下最近要发生的那条。问兄弟叶 MUST NOT 播报同根另一叶子。叶子未命中时 MUST NOT 亲属回落到父根胜出条。
- pending 含全部可调度叶子后，叫醒按条投递，与基础轨 pending 粒度对齐。Pro 仍 MUST NOT 按 `mergePredict` 决定出口。基础轨亲和、预约约定时刻、预估用量整数精度保持现状。
- 仍未归档的 `predict-integer-expect-amount`、`predict-pro-leaf-winner-results`、`predict-tree-root-events` 不代替本变更归档。

## Capabilities

### New Capabilities

（无。直接猜时刻样本、按事件缓存与按根卡面仍归入既有 `prediction`。）

### Modified Capabilities

- `prediction`：时刻头样本改为发生后查询点；Python/Go 按事件给出并缓存每条叶子结果；1 小时与关推演改为按叶裁定、按根过滤；卡面仍按根挑胜出叶；问答按事件读 Go 缓存；模型 version 10 作废旧文件。
- `protocol-contracts`：infer/deliver JSON 与 Go 写回改为每事件一条叶子结果并带 `rootEventId`；pending 与展示可含同根多叶。
- `runtime-platform`：prediction 读目录亲子关系，用于给每条叶子填 `rootEventId`，出口不再按根只留胜出子。

## Impact

- `prediction/trainer.py`、`prediction/service.py`、`prediction/settings.py`：发生后查询点样本、按叶出口、version 10。
- `app/feeding/services/predict_qa.py`、`app/feeding/graphs/nodes/speak_predict.py`：问叶子命中该叶缓存；问根取该根最近一条；禁止兄弟叶误报与亲属回落冒充。
- 兄弟仓 `go_ai_talk`：写回、1 小时、漏记点、pending、叫醒、告警按叶分条；关推演按根拿掉全部子条。
- 兄弟仓 `flutter_ai_talk`：Pro 快照按根收集多叶，卡面取最早叶子展示。
- 需同时发版 `python-prediction`、talk、Go voice 与 Flutter。部署后须重建 version 9 模型。不编写测试文件。
