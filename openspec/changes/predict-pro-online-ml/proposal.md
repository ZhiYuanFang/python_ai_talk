# Proposal

## Why

当前 Pro 轨按 Flutter 预测桶切开学习，样本不够就回落亲和，模型看不见睡眠、配方奶、母乳之间的交错影响，也不是真在线学习：每次历史变动只拿旧模型推理，权重要等新增满 30 条才后台重训。需要改成一宝宝一个在线模型，让机器学习自己根据混合历史给出预测，人不再用亲和规则规定怎么猜下次时刻。

## What Changes

- 学习单元改为一宝宝一个支持增量更新的模型。首训使用该宝宝去掉预约后、按发生时刻最近最多 100 条混合非预约历史，MUST NOT 再按预测桶切开训练。
- 开通/首训门槛保持：宝宝非预约合计不少于 30 条；满 30 条即可用当时最多 100 条起步。
- 此后每新增一条非预约记录，MUST 对该宝宝模型做增量学习，MUST NOT 再按 100 条硬裁新增路径，也 MUST NOT 再等满 30 条才更新模型。学习完成后 MUST 用更新后的模型立即推理并返回 Pro 预测。
- 用户手动修改或删除历史（含补记导致既有记录语义变化）时，MUST 重新拉取去掉预约后的近 100 条非预约并重建该宝宝模型，再用重建后的模型推理。
- 推理出口仍按今日预测桶：合并根只出根级 `nextAt` 且不挂 expect；非合并桶在模型有把握时带用量或用时；进行中非合并计时可带 `expectEndAt`。`mergePredict` 只约束出口与展示，不约束学习时丢掉叶子量。
- **BREAKING**：取消按桶亲和回落。模型未就绪或无法给出某桶时刻时，该桶省略或整次未就绪，MUST NOT 用亲和或基础轨结果冒充 Pro。
- **BREAKING**：取消「CUD 先用旧模型推理、满 30 条后台重训、新模型下次再生效」。
- talk 预测问答仍只传 `wxId` 读 Go；选用 Pro 时继续消费 Pro 格子。基础轨 Flutter 亲和不变。
- 预约事件仍走约定接口，不进在线模型。

跨仓同名变更：`go_ai_talk` 需在 CUD 通知中区分新增与改删，以便 prediction 选择增量学习或重建；Flutter 消费契约保持事件级快照。归档顺序：先归档已完成的 `predict-pro-ml-rail`、`predict-pro-bucket-ml`、`predict-voice-wxid`，再归档本变更。若主规格仍停留在骨架禁模型 API，本变更实现阶段 MUST 把主规格改写为在线学习口径。

本仓假设：补记若不是「最新一条新增」，按改删重建处理。具体在线估计器在 design 选定，但 MUST 支持增量更新，且 prediction 镜像仍禁止 torch。

## Capabilities

### New Capabilities

（无。真在线学习与出口分桶归入既有 `prediction`。）

### Modified Capabilities

- `prediction`：一宝宝一个在线模型；首训近 100 条混合历史；新增逐条学习并立即推理；改删取近 100 条重建；出口仍按今日桶；取消亲和回落与满 30 条后台重训。
- `protocol-contracts`：infer/学习通知须能区分新增与改删；推理响应仍为桶级 `eventId`/`nextAt`/expect/`activeEtas`。
- `runtime-platform`：prediction 镜像允许增量学习所需的轻量依赖；模型卷继续按宝宝落盘；拉样本仍走 history 列表与事件目录。

## Impact

- `prediction/`：在线学习、首训、新增更新、改删重建、按今日桶推理出口。
- `Dockerfile.python-prediction`：保持轻量，按需增加增量学习依赖，仍禁止 torch。
- Go `POST` prediction infer/train 契约与 CUD 通知字段（兄弟仓）。
- `app/feeding/graphs/nodes/speak_predict.py`：仍读 Go；Pro 空结果不得用近 7 日冒充 Pro。
- 基础轨与 Flutter 本地亲和不变。
