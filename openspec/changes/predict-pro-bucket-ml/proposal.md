# Proposal

## Why

`predict-pro-ml-rail` 已让 Pro 轨能训推下次时刻，但推理仍按全宝宝混合最近 30 条、只出 `eventId`/`nextAt`，用量、用时和进行中预计结束都空着。选用 Pro 后提醒、锁屏、语音和卡片因此比基础轨瘦，且学习单元也没有对齐 Flutter 的合并预测桶。Pro 需要按桶自主学习，并把 `expect*` 一并交给消费面。

## What Changes

- 开通门槛保持：宝宝非预约历史合计不少于 30 条。这与学习窗口分开。
- 学习单元对齐 Flutter：`mergePredict=true` 的有子根并入根桶；否则按记录自身事件（叶子或无子根）分桶。预约桶不进间隔/用量/用时模型。
- 每个非预约预测桶用该桶按发生时刻最近至多 30 条学习；不足 30 条则有多少用多少。更早记录不进该桶该次训推。
- 非合并桶：机器学习给出用量或用时，并结合这些维度动态评估下次时刻，不得只按间隔估算。合并根只出根级 `nextAt`，不挂 `expect*`，与基础轨合并根一致。
- 某桶达不到机器学习最基础数据量时，由 `python-prediction` 自写一套与当前 Flutter 亲和算法对齐的回落；回落样本与机器学习相同，仍是该桶最近至多 30 条。对外 Pro 结果仍只来自 prediction，MUST NOT 读 Flutter 本地结果或基础 Redis。
- 推理响应 MUST 带与基础待办对齐的 `expectKind` / `expectDurationSec` 或 `expectAmount`/`expectUnit`（有把握时），并给出非合并进行中的 `activeEtas`（含 `expectEndAt`）。
- talk 选用 Pro 时，用时/用量/`expectEndAt` MUST 读 Pro 格子；格子有数则不得改走基础轨或把近 7 日算法说成 Pro。
- **BREAKING（相对 ml-rail）**：训练/推理样本从「跨事件最近 30 条」改为「每预测桶最近至多 30 条」；推理 MUST 产出 `expect*`（合并根除外）。

跨仓同名变更：`go_ai_talk` / `flutter_ai_talk` 的 `predict-pro-bucket-ml`。归档顺序：先归档已完成的 `predict-pro-ml-rail`，再归档本变更。

## Capabilities

### New Capabilities

（无。按桶机器学习、亲和回落与 expect 输出归入既有 `prediction`。）

### Modified Capabilities

- `prediction`：按 Flutter 预测桶训推；非合并产出用量/用时并据此估下次时刻；不足 ML 下限时 Python 亲和回落；talk 选用 Pro 时消费 Pro 的 expect 格子。
- `protocol-contracts`：推理契约从「至少 eventId/nextAt，expect 可选」改为按桶结果，非合并有把握时 MUST 含 expect*，并含 `activeEtas`。
- `runtime-platform`：prediction 拉样本时还须读事件目录的 `mergePredict`/`eventType`/`parentId`，以及宝宝生日供亲和回落半衰期。

## Impact

- `prediction/`：分桶、按桶 30 条、用量/用时/间隔模型、Python 亲和回落、推理 JSON。
- `app/feeding/graphs/nodes/speak_predict.py`：选用 Pro 时用量/用时/`expectEndAt` 走 Pro 格子。
- 依赖 Go 写入 Pro pending expect 与 Pro active-eta；Flutter 按桶叠加快照。本仓不写 Redis、不改 Flutter UI。
