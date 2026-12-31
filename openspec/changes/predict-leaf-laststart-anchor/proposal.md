# Proposal

## Why

时刻头训练用历史记录发生时刻做查询锚，推理却用墙钟现在。历史没变时，猜点仍会跟着钟往后滑：下午还能猜到今晚睡眠，到夜里会改猜次日凌晨，用时也跟着落到小睡量级。过点后 Go 再用 1 小时留旧和漏记点托住或替换旧猜，卡面继续被墙钟规则改写。产品要去掉基于当前时刻的预测逻辑，持续以该叶自己的上次开始作为预测节点。

## What Changes

- 非预约机器学习时刻 MUST 以该叶自己的上次开始为查询锚。系统 MUST NOT 再用墙钟现在去问下一次何时发生。同一叶 `lastStart` 与混合历史都未变时，仅查询墙钟从上午变到下午，MUST 仍给出同一个 `nextAt`。
- 时刻头训练 MUST 只在该叶自己被记下时取样。查询锚 MUST 为该条开始时刻，标签 MUST 为下一次真实开始相对该锚的剩余时间。系统 MUST NOT 再在两次发生之间的其它混合记录上给该叶收集时刻样本。
- 出口 `nextAt` MUST 还原为 unix 秒，且 MUST 晚于该叶 `lastStart`。系统 MUST NOT 因该点已早于当前墙钟而改猜更晚点，也 MUST NOT 因此省略该叶。过点后 MUST 继续拿着该叶上次开始算出的那个点，直到该叶再次被记下，或该叶 `lastStart` 因删除、改早而回退。
- 下一次用时与用量 expect MUST 用该叶本次已预测的 `nextAt` 取特征。进行中 ETA、间隔告警、卡面倒计时与已超时文案仍可使用当前墙钟。
- **BREAKING（写回）**：Go MUST 删除 1 小时留旧。写回 MUST 采用本次 Python 给出的该叶 `nextAt` 与 expect。该叶 `lastStart` 变大视为真记下并换猜；变小视为回退并换猜。预约与 `activeEtas.expectEndAt` 仍不套机器学习时刻滚动。
- **BREAKING（漏记点）**：Pro 写回 MUST NOT 再生成、追加或保留 `missedTips`。展示 MUST 省略或给空数组。基础轨客户端本地漏记追赶不在本变更范围。
- **BREAKING（模型文件）**：时刻样本定义变化后，`MODEL_VERSION` 升到 12。盘上 version 11 及更早文件视为旧模型，满 30 条后的下一次 train/infer/deliver 按当前 ML 窗重建。只读 status MUST NOT 把 version 11 报成已完成。
- 不改估计器种类、`FEATURE_TAPE`、30 条门槛、unix 秒闸与预约约定时刻。不编写测试文件。

## Capabilities

### New Capabilities

（无。查询锚、过点持有与写回仍归入既有 `prediction` / `protocol-contracts`。）

### Modified Capabilities

- `prediction`：时刻推理改钉该叶上次开始；过点继续返回该点直到该叶再次记下；删除 1 小时留旧与 Pro 漏记点；升模型版本并重建。
- `protocol-contracts`：infer/deliver 可返回已过墙钟但仍晚于 `lastStart` 的 unix 秒 `nextAt`；Go 写回不再套 1 小时、不再写漏记点。

## Impact

- `prediction/trainer.py`、`prediction/service.py`、`prediction/settings.py`：训练取样、推理查询锚、过点出口、用量/用时查询锚、`MODEL_VERSION=12`。
- 兄弟仓 `go_ai_talk`：`predict_pro_writeback.go` 去掉 1 小时裁定与 `missedTips` 写入；过点 `nextAt` 仍写入 pending 与展示。
- 兄弟仓 `flutter_ai_talk`：Pro 卡继续用已有超时展示拿着过点 `nextAt`。Go 不再下发漏记点后，Pro 卡面不再出现「可能漏记」。基础轨本地漏记文案不动。
- 需重部署：`python-prediction`、Go voice。Flutter 无新字段，但 Pro 漏记行会因空数组消失；若要清掉旧 Redis 残留，依赖下一次写回。
- 仍未归档的 `predict-laststart-rollback-and-duration-anchor`、`predict-cud-infer-async-retrain` 等 change 不在本变更里归档。主规格 1 小时裁定仍有按根旧文案，本 delta 按现网按叶裁定改写。
