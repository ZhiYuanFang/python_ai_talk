# Design

## Context

见 `proposal.md` 的 Why。现网 `infer_online` / `infer_device` 用 `query_at = time.time()`，`nextAt = query_at + remaining`，并丢掉不晚于该查询锚的点。训练却在每条混合记录开始后，给每个仍会再出现的叶子收集剩余时间。历史不变时，睡眠猜点会随墙钟从晚上滑到次日凌晨，用时也跟着预测开始钟点变成小睡量级。Go `adjudicatePredictProItem` 再用 `now - 旧 nextAt <= 3600` 留旧，超时换猜时写入 `missedTips`。

约束：Python、Go 一起改；升 `MODEL_VERSION` 到 12；不改估计器；不编写测试文件。主规格若干出口仍写按根，现网已按叶分条；本 delta 按现网叶子语义改。仍未归档的前序 change 不在本变更归档。

## Goals / Non-Goals

**Goals:**

- 时刻训练与推理都钉在该叶自己的上次开始。
- 过点后继续返回并写回该点，直到该叶再次记下或 `lastStart` 回退。
- 删除 1 小时留旧与 Pro 漏记点。
- 下一次用量与用时都按预测 `nextAt` 取特征。

**Non-Goals:**

- 不改进行中 ETA、间隔告警、卡面倒计时所用的当前墙钟。
- 不改基础轨本地漏记追赶与 Flutter 基础轨「可能漏记」文案。
- 不改预约约定时刻、30 条门槛、`FEATURE_TAPE`、unix 秒闸。
- 不把其它叶新记录从混合特征里拿掉。该叶 `lastStart` 未变时，其它叶写入仍可改变 tape 与钉扎量，因此该叶 `nextAt` 仍可重算。
- 不编写测试文件，不在本变更归档前序 change。

## Decisions

### 1. 每叶用自己的 lastStart 做查询锚

`_predict_leaf_item` 不再接收全局 `now`。对该叶取 `lastStart`，`build_features(..., last_start)`，`nextAt = lastStart + remaining`。`remaining` 仍须为正，且 `nextAt` 须为 unix 秒。`infer_online` 按叶循环，不再用同一个墙钟锚扫全部叶子。

备选：用窗内最近一条任意记录当锚。否决，现网该锚仍会给出凌晨睡眠和短用时。  
备选：只改推理、训练仍用混合发生点。否决，训练会继续学“上次开始之后已过了几小时”，推理却永远问已过 0 小时，分布对不齐。

### 2. 训练只在该叶自己被记下时取样

`fit_online_model` 在追加一行后，只给该行叶子收集一条时刻样本：查询锚为该行 `startTime`，历史含本行，标签为该叶下一次真实开始减该锚。其它叶不再因这条记录被取样。用量、用时样本仍用开始前历史，查询锚仍为该条开始。

剩余秒在数值上等于该叶间隔，但头仍回归特征后的剩余时间，出口仍还原 unix 秒。系统继续禁止用间隔中位数补点。

备选：保留混合发生点样本，推理时把 elapsed 强行置 0。否决，特征里的查询钟点仍会对不齐。

### 3. 过点不再用墙钟过滤

`nextAt <= lastStart` 才省略。`nextAt` 早于墙钟但仍晚于 `lastStart` 时必须出口。Go 写回同样接受这种点，写入展示与 pending。Flutter 沿用已有超时展示。叫醒延时在 `nextAt` 已过时按现逻辑落到 0 或跳过超长延时，本变更不新做补叫。

备选：过点后省略该叶。否决，与“持续拿着上次开始算出的点”冲突。  
备选：过点后让 Python 再猜一个未来点。否决，那就是回到墙钟滑动。

### 4. 写回改为采用本次叶子结果，并清空漏记点

`adjudicatePredictProItem` 去掉 `predictProHoldSec` 与 1 小时分支。顺序：无效 unix 秒作废 → 采用本次 Python 叶结果 → Python 省略则省略。`lastStart` 变大或变小都自然换猜。`forceReplace` 不再承担突破留旧。所有写出条目 `MissedTips = nil`。刷新与 CUD 都直接写本次 Python 结果。

备选：`lastStart` 未变时 Go 继续冻住旧展示。否决，其它叶写入后 Python 重算的新点应能上卡；1 小时已删，不必再做无限留旧。  
备选：过点后才开始记漏记。否决，产品明确不要漏记点。

### 5. 用量也改到预测 nextAt，ETA 仍用现在

`_attach_expect` 的 amount 与 duration 都用本次 `nextAt` 做查询锚。`predict_leaf_duration` 服务进行中 ETA，调用方继续传入当前时刻。告警继续用 `now - lastStart`。

备选：用量仍用当前墙钟。否决，下一次用量应对齐“那一次开始时”的钟点，与用时一致。

### 6. 升 MODEL_VERSION 到 12

样本定义变了，version 11 权重不能继续推理。满 30 条后的下一次 train/infer/deliver 重建；status 对 version 11 报未完成。特征维与头结构不变。

## Risks / Trade-offs

- [过点叶子会一直显示超时，直到补记] → 产品已接受；喝水、零食等久未记录的叶会停在旧猜点，卡面用现有超时文案。
- [只发 Python、不发 Go] → JSON 已含过点，展示仍可能被 1 小时留旧或漏记点改写。发版必须同时包含 voice。
- [只发 Go、不发 Python] → 写回不再留旧，但 Python 仍按墙钟给未来点，过点持有不会出现。
- [其它叶写入后该叶 nextAt 仍可能变] → 查询锚不变，混合特征变了。这与“钉住该叶上次开始”一致，不是回到墙钟滑动。
- [叫醒对已过点不再提前响] → 过点持有期间 pending 仍保留该点；是否补发即时叫醒不在本变更展开。
- [旧 Redis 仍留 missedTips] → 下一次成功写回清空。
- [主规格按根旧文案] → 本 delta 按现网按叶改写；归档时再与前序 change 对齐。

## Migration Plan

1. 先发 `python-prediction`，`MODEL_VERSION=12`，满门槛宝宝在下一次 infer/deliver 重建。
2. 再发 Go voice，去掉 1 小时与漏记点，接受过点 `nextAt`。
3. 对目标宝宝做一次快照刷新或 CUD 写回，换上按上次开始算出的点，并清掉旧漏记点。
4. 回滚时两进程一起回到上一版；version 12 文件对旧进程视为未知版本，需一并回退或删模后重建。

## Open Questions

无。过点持有、不要漏记点、查询锚为该叶上次开始，都已确认。
