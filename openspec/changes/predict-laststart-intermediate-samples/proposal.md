# Proposal

## Why

时刻推理已钉在该叶上次开始，其它记录仍会进入混合特征，因此中间新记录本来就会改该叶 `nextAt`。但 version 12 只在该叶自己被记下时取样：查询锚是该条开始，tape 停在该条。线上推理却是查询锚仍为上次开始，tape 已含这次开始之后的其它记录。模型没有学过这种中间状态，少量 AD、拉屎就能把睡眠点从傍晚推到次日凌晨，用时也跟着掉到小睡量级。

## What Changes

- 时刻头训练 MUST 继续保留该叶自己开始时的样本：查询锚为该条开始，历史含本行，标签为下一次真实开始减该锚。
- 该叶两次发生之间每出现一条其它混合非预约，MUST 再给该叶收集一条中间样本。查询锚 MUST 仍为该叶上次开始，MUST NOT 改成这条中间记录自己的发生时刻。历史 MUST 含这条中间记录。标签 MUST 仍为该叶下一次真实开始减该叶上次开始。已过时长 MUST 仍按查询锚相对该叶上次开始计算，因此中间样本的已过时长为 0。
- 推理 MUST 继续用该叶上次开始做查询锚，并继续看见当前完整混合窗，包括该叶上次开始之后的其它记录。其它记录 MUST 仍可改变该叶 `nextAt`。系统 MUST NOT 把上次开始之后的记录从推理特征里拿掉。
- 系统 MUST NOT 回到 version 11：MUST NOT 用中间记录自己的发生时刻当查询锚，MUST NOT 让剩余时间随墙钟缩短。
- 系统 MUST NOT 用观察间隔中位数、人工上限或截断把 `nextAt` 拉回往常间隔。中间记录造成的修正 MUST 由时刻头自己给出。
- 过点后继续持有该叶上次开始算出的点、删除 1 小时留旧与漏记点、用量/用时按预测 `nextAt` 取特征，这些既有行为保持不变。
- **BREAKING（模型文件）**：时刻样本定义再次变化后，`MODEL_VERSION` 升到 13。盘上 version 12 及更早文件视为旧模型，满 30 条后的下一次 train/infer/deliver 按当前 ML 窗重建。只读 status MUST NOT 把 version 12 报成已完成。
- 不改估计器种类、`FEATURE_TAPE`、30 条门槛、unix 秒闸、预约约定时刻、进行中 ETA 墙钟、Go 写回与 Flutter 字段。不编写测试文件。

## Capabilities

### New Capabilities

（无。中间样本、查询锚与模型版本仍归入既有 `prediction`。）

### Modified Capabilities

- `prediction`：时刻头在该叶自己开始之外，还要在两次发生之间的其它混合记录上，以该叶上次开始为查询锚收集中间样本；推理继续看见这些中间记录；升模型版本并重建 version 12。

## Impact

- `prediction/trainer.py`、`prediction/settings.py`：中间样本收集、`MODEL_VERSION=13`。推理查询锚与出口形状可保持现网 lastStart 语义。
- 只读 status 须把 version 12 识别为旧模型。
- 兄弟仓 `go_ai_talk`、`flutter_ai_talk` 无新字段。部署后须重建 version 12 模型，睡眠等叶的 `nextAt` 会按新样本重算。
- 一次重建的时刻样本数会接近「混合条数 × 已发生叶子数」，高于 version 12 只按该叶自己发生点取样。
- 仍未归档的 `predict-leaf-laststart-anchor`、`predict-pro-leave-one-out-reason` 等 change 不在本变更里归档。
