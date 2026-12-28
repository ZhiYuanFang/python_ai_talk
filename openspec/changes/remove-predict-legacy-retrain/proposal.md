# Proposal

## Why

在线学习已经改成「每新增一条就增量学习并立刻推理」，但 `python-prediction` 仍留着旧方案的「距上次训练又新增满 30 条就后台整模重训」。这段残留会让排查、对接和展示态把首训门槛 30 条误判成还要再等一轮后台重训。需要把旧计数、后台线程、重训回调和响应字段删掉，让运行行为重新对齐现行在线学习口径。

## What Changes

- 删除新增路径上的 `createsSinceTrain` 计数、满 30 次新增触发的后台重建、同宝宝重训单飞，以及写 `model.joblib.retrain` 旁路后回调 Go 的逻辑。
- 新增非预约后 MUST 只做增量学习，学完立即用更新后的模型推理并返回；MUST NOT 再因累计新增条数启动后台重训。
- 改删、补记、无 version 3 模型时的同步重建保持不变：仍在当次 train/infer 请求内完成，不属于本变更要删的后台路径。
- 首训门槛仍是宝宝非预约合计不少于 30 条；该 30 只用于首次产出模型，不再兼作后台重训阈值。
- infer 成功响应不再把「已启动后台重训」当作有效状态；Go 若仍读取 `retrainStarted`，缺省或恒为未启动即可，本仓不再因此回调 `/voice/internal/api/predict/pro/retrain-done`。
- prediction 不再为重训回调读取 `VOICE_SERVICE_URL`。talk 侧既有 voice 地址配置不在本变更范围。
- 兄弟仓 `go_ai_talk` 仍可能保留 `retrainStarted` 解析、`retraining` 展示态和 `retrain-done` 入口；本仓先停发。Go/Hub 侧旧字段清理可另开变更，不阻塞本仓删除。

本仓假设：盘上 meta 若仍带旧字段 `createsSinceTrain`，下次成功学习或重建时不再写回即可，不必单独扫盘清洗。

## Capabilities

### New Capabilities

（无。删除旧后台重训仍归入既有 `prediction` 与 `protocol-contracts`。）

### Modified Capabilities

- `prediction`：新增学习后不得再按累计新增满 30 条启动后台重训；学习与推理只走逐条增量或当次同步重建。
- `protocol-contracts`：infer 成功响应不再表示后台重训已启动；prediction 不再向 voice 发送重训完成回调。

## Impact

- `prediction/service.py`、`prediction/model_store.py`、`prediction/settings.py`：去掉后台重训、回调与仅服务于该路径的配置读取。
- infer JSON：`retrainStarted` 不再作为有效业务信号。
- 需重部署：`python-prediction`。
- 不改 talk 预测问答、不改 Flutter、本仓不改 Hub 页面。
