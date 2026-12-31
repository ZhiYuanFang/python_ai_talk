# Proposal

## Why

线上给宝宝补记一条晚间睡眠后，下一次睡眠猜到次日凌晨；删掉这条补记后，展示仍停在次日凌晨，`lastStart` 也还钉在已删记录上。同时预计睡眠用时落在白天小睡量级，而该宝宝夜里长睡多为十余小时。删改后 Python 已按新窗重算，卡面却被 1 小时留旧整条冻住；用时头训练用该次开始钟点，推理却用当前下午时刻。

## What Changes

- 某叶本次 Python 给出的 `lastStart` 若小于展示里该叶旧 `lastStart`，MUST 立即作废旧猜，改用本次未来 `nextAt` 与 expect。删除或改早最近一次发生后，MUST NOT 再因旧 `nextAt` 仍在未来、或 `now - 旧 nextAt <= 3600` 而留下旧时刻、旧用时或旧 `lastStart`。
- 上述回退作废 MUST NOT 把旧猜写入漏记点。旧猜作废是因为历史被改删，不是漏记。
- `lastStart` 变大仍按现规则视为真记下并立刻换猜。`lastStart` 未变时，普通 CUD 仍套 1 小时留旧。手动刷新与重训完成二次写回仍可突破留旧。
- 下一次用时 expect MUST 用该叶已预测的 `nextAt` 作为查询锚，与训练时“该次开始钟点”对齐。MUST NOT 再用当前墙钟时刻去估下一次用时。
- 时刻头推理仍 MUST 使用当前时刻。用量 expect 本变更仍用当前时刻。进行中 ETA 仍用当前时刻估尚未结束的用时。
- 不升 `MODEL_VERSION`，不改特征公式、出口字段、30 条门槛与 unix 秒闸。加上补记后模型给出次日凌晨，不在本变更里改估计器。

## Capabilities

### New Capabilities

（无。写回作废与用时查询锚仍归入既有 `prediction` / `protocol-contracts`。）

### Modified Capabilities

- `prediction`：`lastStart` 回退时立刻换猜且不记漏记；下一次用时按预测开始时刻取特征；夜里长睡的预计用时须回到已观察夜睡量级。
- `protocol-contracts`：Go 写回在 `lastStart` 回退时不得继续套 1 小时留旧；Python 下一次 `expectDurationSec` 按预测 `nextAt` 给出。

## Impact

- `prediction/trainer.py`：下一次用时 `_attach_expect` 改用该叶 `nextAt` 做查询锚；时刻头仍用当前时刻。
- 兄弟仓 `go_ai_talk`：`adjudicatePredictProItem` 在新 `lastStart` 小于旧值时强制换猜，且不把旧猜记入 `missedTips`。
- 需重部署：`python-prediction` 与 Go voice。Flutter 字段无需因本变更发版。
- 仍未归档的 `predict-cud-infer-async-retrain` 等 change 不代替本变更归档。主规格里 1 小时裁定仍写按根，本 delta 按现网已落地的按叶裁定来改。
