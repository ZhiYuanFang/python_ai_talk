# Proposal

## Why

当前时刻特征只稳定看见最近 8 条混合流水和夜间用时摘要。白天用量、白天用时，以及其他事件的量，只要后面连续记下若干条别的记录，就会从当次特征里掉出去。睡眠因此可能看不见刚发生的配方奶毫升，其它桶也同样看不见彼此最近的用量或用时。本变更只保证这些量对当次推理稳定可见，不规定下次时刻必须后移。

## What Changes

- 推理与学习特征 MUST 钉住各用量、用时事件最近一次已完成的量。用量事件钉最近正用量，用时事件钉最近正用时；进行中、尚无结束的用时 MUST NOT 当作已完成用时。缺项填 0。
- 这些钉扎量 MUST 对所有预测桶可见。预测睡眠 MUST 能看见最近配方奶用量，预测配方奶 MUST 能看见最近睡眠用时。MUST NOT 按事件是否为睡眠另开一套规则。
- 混合 8 条回看与既有夜间维继续保留。权重仍由在线估计器学习。系统 MUST NOT 人工规定“长觉必推迟”或“吃多必推迟”，也 MUST NOT 在推理时放大这些钉扎量。
- **BREAKING（模型文件）**：特征维变化后 `MODEL_VERSION` 升到 8。盘上 version 7 及更早文件视为 legacy，满 30 条后的下一次 train/infer/deliver 按当前 ML 窗重建。只读 status MUST NOT 把 version 7 报成已完成。
- 出口 JSON 字段、unix 秒闸、Go 写回与 1 小时裁定保持不变。本变更不改训练查询锚，不改混合回看条数，不引入 torch。

## Capabilities

### New Capabilities

（无。钉住跨事件最近用量/用时仍归入既有 `prediction`。）

### Modified Capabilities

- `prediction`：当次特征须稳定看见各用量、用时事件最近已完成量，且这些量对所有预测桶可见；不保证下次时刻后移；version 7 作废并重建。

## Impact

- `prediction/trainer.py`、`prediction/settings.py`：追加各事件最近用量/用时槽，升模型版本。
- `prediction/service.py`：继续用现有 `is_online_model` / legacy 重建与只读 status。
- 盘上 `model.joblib`：部署后 version 7 文件需在下次学习/推理路径重建。
- 需重部署：`python-prediction`。Go / Hub / Flutter 字段无需因本变更发版。
- 与进行中的 `predict-robust-online-next-at` 衔接：该变更负责 huber 与 version 7；本变更在 version 7 特征上再钉跨事件用量/用时，版本升到 8。
