# Design

## Context

见 `proposal.md`。`predict-pro-ml-rail` 已实现：prediction 按全宝宝最近 30 条非预约拟合间隔，infer 只返回 `eventId`/`nextAt`/`title`；Go 写 Pro pending 时不带 expect，并把 Pro active-eta 写成空表。Flutter 叠加快照只换根 `nextAt`，亲和 expect 仍留在卡上。Flutter 预测桶：`mergePredict` 根并桶，否则按叶子；talk 冷路径 `predict_algo.py` 仍是旧三档投票，不能当 Pro 回落。

## Goals / Non-Goals

**Goals:**
- 按 Flutter 桶、每桶最近至多 30 条训推。
- 非合并 ML 给出用量/用时，并据此估 `nextAt`。
- 未达 ML 下限时，prediction 内自写 Flutter 亲和；回落窗与 ML 相同。
- 推理输出 expect 与 activeEtas。

**Non-Goals:**
- 不改开通门槛（仍为宝宝非预约合计 ≥ 30）。
- 不让 prediction 写 Redis，不让 Flutter 直连 prediction。
- 不把 talk 的 `predict_algo.py` 或 Flutter 进程当作 Pro 回落。
- 不把预约纳入间隔/用量/用时模型。

## Decisions

1. **分桶与 Flutter `predictionBucketKeyForEventId` 同构**  
   读 `event/options` 的 `parentId`/`mergePredict`/`eventType`/`isAppointment`。合并根只训 `nextAt`；非合并叶子各自训间隔+用量或用时。

2. **窗口：每桶最近至多 30 条**  
   拉全量 v2/list 后去预约、分桶、按 `start_time` 截断。不足 30 条有多少用多少。开通/首训仍看宝宝合计 ≥ 30。

3. **非合并两段模型**  
   先拟合 duration 或 amount，再把上次/预测用量或用时作为间隔模型特征，得到 `nextAt`。`one` 类只估时刻。sklearn 轻量树模型，禁止 torch。

4. **ML 下限**  
   间隔/用量/用时各自至少 4 条有效训练行才拟合；否则该输出走亲和。亲和自身仍按 Flutter：至少 2 个有效间隔样本才给 `nextAt`。

5. **亲和回落在 prediction 包内重写**  
   对齐当前 Flutter：钟点亲和、月龄半衰期、直方图护栏、非合并挂 expect、合并根不挂 expect、漏记追赶。半衰期读既有 birthday 接口。样本窗=该桶最近至多 30 条，不用近 7 日。

6. **推理 JSON**  
   `events[]` 含桶 `eventId`、`nextAt`、`title`、可选 `parentEventName` 与 expect*；`activeEtas[]` 对齐基础 ETA 字段。Go 负责写 Redis。

7. **talk**  
   继续只传 `wxId`。Pro 格子有 expect/`expectEndAt` 则用之；无数不改读基础轨。

## Risks / Trade-offs

- [单桶样本少] → 允许亲和回落，避免 Pro 空白；回落仍走 prediction 出口。  
- [合并根无法挂 expect] → 与基础轨合并根一致，不算变瘦。  
- [亲和与 ML 数字不同] → 产品接受；禁止混用基础 Redis。  
- [目录 mergePredict 变更] → 下次训推按当时目录重分桶。

## Migration Plan

1. 先发 prediction（新 infer 字段，旧 Go 可忽略未知字段但不完整）。  
2. 再发 Go 写入 expect 与 activeEtas。  
3. 最后发 Flutter 按桶消费快照。  
回滚：恢复 ml-rail 的混合 30 条与仅 nextAt 推理。

归档顺序：先归档已完成的 `predict-pro-ml-rail`，再归档本变更。ml-rail 合并后主规格会出现「跨事件最近 30 条」的训推/契约标题。本变更实现阶段 MUST 把这些主规格改写为按桶窗口与 expect 必出；若主规格已写妥，归档本变更可 `--skip-specs`。若走合并 delta，归档时 MUST 把下列 ml-rail 标题改成与本变更 ADDED 要求一致，避免主规格同时保留两套窗口：

- `prediction`：`python-prediction SHALL 提供按宝宝训练与推理`、`首训与增量重训阈值`
- `protocol-contracts`：`prediction 训练推理内部契约`

## Open Questions

- 无。亲和回落样本已定为该桶最近至多 30 条。
