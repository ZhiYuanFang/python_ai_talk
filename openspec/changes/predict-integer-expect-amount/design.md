# Design

## Context

见 `proposal.md` 的 Why。当前 Pro 用量头在 `prediction/trainer.py` 以 `float(amt)` 挂出，`prediction/service.py` 装饰时原样保留。基础轨 `predict_algo.py` 把加权中位数写成 `float(amt_med)`。talk `format_go_measure_answer` 对非整数走 `str(num)`。Go `formatExpectAmountNumber` 与 Flutter `_formatExpectAmountNumber` / 准确率 `_formatAmountNumber` 在非整数时留 1 位小数。用时秒已经 `int(round(...))`，用量没有对齐。

约束：四舍五入半档向上；JSON 仍用 number；不升 `MODEL_VERSION`；历史实记用量不动。兄弟仓 Go/Flutter 是产品路径，apply 时一起改。进行中的 `predict-pro-leaf-winner-results`、`predict-tree-root-events` 未归档，本变更不改它们的身份契约。

## Goals / Non-Goals

**Goals:**

- 预测出口、基础轨算法、写回存储与对外播报/卡面的预估用量都是整数。
- 旧 Redis / 旧快照小数在读侧按同一规则收成整数。
- 收成后不再为正时省略用量格。

**Non-Goals:**

- 不改估计器、特征、`MODEL_VERSION`、训练标签里的历史用量。
- 不改历史实记 `eventNumber`、用时秒、时刻、unix 秒闸。
- 不把「个位数用量」量级闸改成别的含义。
- 不改预约约定时刻，不改历史库里的预约 `expectAmount`。
- 不编写测试文件。

## Decisions

### 1. 源头四舍五入，展示再兜底

Pro 在用量头出口把正用量收成整数；基础轨在加权中位数出口收成整数。Go 写回 pending/展示/叫醒前再收一次。talk、Go 推送、Flutter 卡面与准确率预估标签按同一规则兜底旧小数。

备选：只改展示格式。否决，JSON 与 Redis 仍会带着 `120.4`，问答和推送会各说各的。

### 2. 半档向上，不用 Python 银行家舍入

正数统一：`120.4→120`，`120.5→121`。Python 不用内置 `round()`（银行家舍入会把 `120.5` 收成 `120`）。正数用 `math.floor(x + 0.5)`。Go `math.Round`、Dart `.round()` 对正数已是半档向上。JSON 继续 number，Python 可写 `int`，Go 仍用 `float64` 存整数值。

备选：一律截断。否决，用户要的是四舍五入到个位。

### 3. 收成后非正则当没有用量把握

用量头或中位数若收成 `0`，MUST 不带 `expectKind=amount`。用时格不受影响。问答读到旧小数收成 `0` 时，按既有缺格规则处理。

备选：输出 `0`。否决，现有契约把 0/空视为没有用量。

### 4. 不升模型版本

用量头仍按毫升学习；只改出口精度。盘上 version 9 文件继续可用。

备选：升 version 并重建。否决，这不是特征或估计器变化。

### 5. 历史实记与预估分开

训练特征、`eventNumber`、准确率「实际用量」保持原值。只把预估用量显示成整数。基础轨 Flutter 本地 `resolveWinningExpect` 给出的预估用量也在出口收成整数，避免卡面仍出现小数。

## Risks / Trade-offs

- [旧 Redis 仍是小数] → 写回与读侧展示/问答都收成整数；下一次成功写回后存储变为整数。
- [Python `round()` 半档不准] → 共用半档向上辅助函数，禁止内置银行家舍入。
- [只改 Python、Go/Flutter 未发] → 展示层先发兜底，避免卡面继续露小数。
- [准确率共用格式函数] → 只把预估用量收成整数再格式化；实记用量格式不动。
- [基础轨快照缓存旧小数] → talk 还原缓存或播报时再收成整数。

## Migration Plan

1. Python Pro 出口与装饰、talk 基础轨算法与问答收成整数。
2. Go 写回、pending、快照 GET、到点推送收成整数并改展示格式。
3. Flutter 卡面、本地基础轨预估、准确率预估标签只显示整数预估用量。
4. 同时部署 `python-prediction`、talk、Go voice、Flutter。回滚恢复小数出口与 1 位小数格式；模型文件无需重建。

## Open Questions

（无。源头四舍五入、半档向上、收成 0 则省略、不升模型版本，均已按探索默认锁定。）
