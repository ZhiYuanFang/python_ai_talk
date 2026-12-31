# Proposal

## Why

Pro 推理已经给出下次时刻、用量/用时和进行中结束时刻，但 Hub 与卡面都看不到这次为什么是这个点。开发运维主要看 Hub 总览，需要对每条 Pro 推断读到：哪些事件影响了它、该叶往常规律是什么、所以这次预测该点会用时或用量多少。

## What Changes

- 每条成功的 Pro 叶子 `nextAt`（含其用量或用时 expect）以及每条进行中 ETA 结束预测，MUST 带预测原因。原因 MUST 含三段：影响事件、该叶往常规律、本次结论。
- 影响事件 MUST 用「从当次推理特征窗抽掉一条混合记录再推理」的差值认定。系统 MUST NOT 只列出近窗记录却不给差值，MUST NOT 用 LLM 编造影响。
- 用户侧（Hub 总览与 Flutter Pro 卡）影响列表 MUST 只保留变化最大的 3 条。不足 3 条时有几条给几条。
- 往常规律 MUST 来自该叶已观察间隔，以及该叶已观察用时或用量；MUST 与模型本次给出的间隔、用时或用量分开写。系统 MUST NOT 用中位数改写 `nextAt` 或 expect。
- Go 写回 MUST 把原因写入 Pro 展示快照。Hub 设备预测总览 MUST 能展开看到该原因。Flutter Pro 卡 MUST 展示同一份原因。pending 叫醒项 MUST NOT 要求携带原因。
- 不改估计器、`MODEL_VERSION`、`FEATURE_TAPE`、30 条门槛、unix 秒闸、预约约定时刻、基础轨本地预测与语音播报模板。不编写测试文件。

## Capabilities

### New Capabilities

（无。预测原因仍归入既有 `prediction` / `protocol-contracts`。）

### Modified Capabilities

- `prediction`：Pro 的 `nextAt`、expect 与进行中 ETA 成功出口 MUST 带抽掉一条再推理的原因；Hub 总览与 Pro 卡 MUST 展示往常规律、最多 3 条影响事件和本次结论。
- `protocol-contracts`：infer/deliver 成功 JSON、Go 展示快照与 Hub 总览 MUST 能读到原因字段；pending 不要求带原因。

## Impact

- `prediction/trainer.py`、`prediction/service.py`：完整推理后对特征窗逐条抽掉重推，汇总往常统计，出口原因。
- 兄弟仓 `go_ai_talk`：prediction 客户端、写回展示、Hub `device-overview` 与 `history.html` 总览表。
- 兄弟仓 `flutter_ai_talk`：Pro 快照解析与预测卡展示原因。
- 需重部署：`python-prediction`、Go voice（含 Hub 静态页）、Flutter。进行中的 `predict-leaf-laststart-anchor` 等 change 不在本变更归档。
- 一次 infer 会对每叶大约重推特征窗条数次，写回耗时会上升。
