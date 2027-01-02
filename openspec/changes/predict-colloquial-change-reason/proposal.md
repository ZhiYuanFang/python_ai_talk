# Proposal

## Why

Pro 预测原因已经能对照本来预计和当前预计，但给家长看的综合因素几乎只剩钟点加事件名，例如 `10:00 辅食；12:20 换尿布`。用户看不出这些事把这次预测推晚了、推早了，还是改了用量用时。进行中 ETA 原因还在写「抽掉某条后结束时刻变化多少秒」。用户已确认：原因是给用户看的，因素继续露出钟点，多条因素合成一句，进行中 ETA 也改成白话。

## What Changes

- 叶子原因 MUST 改成家长能懂的一句或连贯几句：写出本来预计，把最多 3 条今日综合因素合成一句并保留各条钟点与事件名，再写出调整后的当前预计。MUST 说明这次相对本来预计是晚了、早了，或用量用时多了、少了。MUST NOT 只罗列因素钟点。
- 因素 MUST 继续露出钟点。客户端 MUST 把这些钟点显示为相对日加时分，MUST NOT 写年。今天也 MUST 写出日词，例如 `今天 10:00`。
- 进行中 ETA 原因 MUST 同样改成白话：可保留已观察用时，把影响记录合成一句并保留钟点，再写出预计结束时刻。MUST NOT 再写「抽掉」或「变化多少秒」。
- 本来预计、综合因素选取、最多 3 条、抽掉一条再推理的内部字段保持不变。Flutter 根卡、近窗卡与 Hub 总览 MUST 展示这套白话原因。不改 `nextAt`、expect、进度告警、`MODEL_VERSION`、基础轨。不编写测试文件。不部署，除非用户明确要求。

## Capabilities

### New Capabilities

（无。白话预测原因仍归入既有 `prediction` / `protocol-contracts`。）

### Modified Capabilities

- `prediction`：叶子与进行中 ETA 的原因改为面向用户的白话叙事；综合因素合成一句并保留钟点。
- `protocol-contracts`：infer/deliver 与 Pro 展示原因的 `summary` 改为白话句；客户端按相对日展示其中钟点。

## Impact

- `prediction/reason.py`：重写叶子与 ETA 的 `summary` 白话句。
- 兄弟仓 `flutter_ai_talk`：根卡、近窗卡改为展示白话原因，钟点用相对日。
- 兄弟仓 `go_ai_talk`：Hub 总览原因改为同一套白话句。
- 主规格尚未合并钟点原因与今日综合因素；本 delta 按现网原因字段来写。前序未归档 change 不在本变更归档。
- 需发版：`python-prediction`、Go voice（含 Hub 静态页）、Flutter App。不升模型版本。
