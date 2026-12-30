# Proposal

## Why

预估用量现在从用量头或基础轨中位数原样带出小数，卡面、推送和语音问答再各自格式化，同一条预测可能出现 `120.4` 或 `120.37`。用户要求预估用量精确到个位数、不要小数。这与现有规格里「不要给出个位数用量」不是同一件事：后者禁止量级错误，这次要把对外用量收成整数。

## What Changes

- Pro 推理给出的正 `expectAmount` MUST 四舍五入为整数。`120.4` 为 `120`，`120.5` 为 `121`。四舍五入后不再为正时，MUST 视为没有用量把握，不带 `expectKind=amount`。
- 基础轨近 7 日算法给出的预计用量，以及 talk 用量问答播报，MUST 同样是整数。
- Go 写回后的 Pro 展示、pending 与到点叫醒 MUST 保存并使用整数用量。读到旧小数时 MUST 按同一规则收成整数再展示或播报。
- Flutter 预测卡、准确率标签 MUST 只显示整数用量，MUST NOT 再留 1 位小数。
- 历史实记用量、用时秒、时刻、估计器与 `MODEL_VERSION` MUST 保持现状。本变更只改预估用量的对外精度。
- 进行中的 `predict-pro-leaf-winner-results`、`predict-tree-root-events` 仍未归档；本变更不代替归档。

## Capabilities

### New Capabilities

（无。预估用量整数精度仍归入既有 `prediction`。）

### Modified Capabilities

- `prediction`：Pro 与基础轨预估用量、用量问答播报 MUST 为整数；展示与推送不得再出现小数。
- `protocol-contracts`：infer/deliver 成功 JSON 与 Go 写回的 `expectAmount` MUST 为整数。

## Impact

- `prediction/trainer.py`、`prediction/service.py`：用量头出口四舍五入。
- `app/feeding/services/predict_algo.py`、`predict_qa.py`：基础轨预计用量与播报收成整数。
- 兄弟仓 Go：写回、pending、快照、到点推送按整数用量。
- 兄弟仓 Flutter：卡面与准确率标签只显示整数用量。
- 不升模型版本，不编写测试文件。需发版 `python-prediction`、talk、Go voice 与 Flutter 预测页。
