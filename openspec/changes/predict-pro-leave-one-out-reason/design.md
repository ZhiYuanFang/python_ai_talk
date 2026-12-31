# Design

## Context

见 `proposal.md` 的 Why。现网 Python infer/deliver 只出口叶子 `nextAt`、expect 与 `activeEtas`。Go 写回展示后，Hub `device-overview` 与 Flutter Pro 卡只画时刻和用量/用时。时刻特征看见最近 `FEATURE_TAPE`（32）条混合记录，以及各叶最近已完成用量/用时。树模型不会直接给出「哪条记录把点推动了多少」。

约束：抽掉一条再推理；用户侧只留变化最大的 3 条；不升 `MODEL_VERSION`；不编写测试文件。Hub 总览保持只读，不在刷新时重算。前序未归档 change 不在本变更归档。

## Goals / Non-Goals

**Goals:**

- 每条成功叶子预测和每条正 `expectEndAt` 的 ETA 都带三段原因。
- 影响用 leave-one-out 差值，展示最多 3 条。
- Hub 与 Flutter Pro 卡读展示快照里的同一份原因。

**Non-Goals:**

- 不改基础轨、预约、语音播报、小组件、Live Activity。
- 不把原因写入 pending 叫醒。
- 不用 LLM、SHAP 或只罗列近窗而不给差值。
- 不用往常中位改写 `nextAt` 或 expect。
- 不在 Hub 只读总览里触发 infer。

## Decisions

### 1. 原因在 Python 完整推理之后计算

先按现网路径得到该叶 `nextAt` 与 expect，或该次 ETA 用时。再对特征窗做 leave-one-out。这样差值相对的是用户已经看到的那个点。

备选：Hub 刷新时现算。否决，总览现在只读 Redis，且会把推理负载放到管理页。  
备选：Go 或 Flutter 本地拼原因。否决，两端都看不到模型和特征窗。

### 2. 抽掉范围是当次特征窗里的最近 32 条混合记录

候选与时刻特征 tape 对齐。抽掉一条后，用剩余完整推理窗重算特征（含钉扎量），再只重推当前叶或当前 ETA。不足 32 条则有几条抽几条。

备选：对最多 1000 条 ML 窗逐条抽掉。否决，一次 infer 会到上万次重推。  
备选：只把 32 条列出来。否决，用户已选定差值。

抽掉该叶当前 `lastStart` 那一条时，重推按回退后的上次开始计算；若该叶因此给不出点，该条仍可进入影响候选，差值按「本次点消失」处理并参与排序。

### 3. 叶子排序键先看 `|ΔnextAt|`，再看 expect 差值

每条候选记下 `nextAtDeltaSec`，以及用时秒差或用量差。排序先比时刻差绝对值，相同再比 expect 差绝对值。ETA 只比 `|ΔexpectEndAt|`（或预计用时差）。取前 3；变化为 0 的条目排在后面，不够 3 条有变化时仍可补到 3 条，便于对照。

备选：把秒和毫升加成一个分数。否决，量纲不同。

### 4. 往常规律用该叶已观察统计，和模型结论分开

`usualGapSec` 用该叶已记住的间隔中位（与现网 `medianSec` 同源）。用时叶给 `usualDurationSec`，用量叶给 `usualAmount` 与单位，取该叶窗内已完成观察的中位。本次结论写模型给出的 `nextAt`、间隔 `nextAt - lastStart`、expect 或 `expectEndAt`。中文摘要可以并列这两个数，但不得写成「所以按中位加出 nextAt」。

备选：往常也走模型。否决，那就不再是「往常规律」。

### 5. 展示快照带原因，pending 不带

字段挂在叶子事件与 ETA 上，例如 `reason.usual`、`reason.influences`、`reason.conclusion`。`fromPythonEvent` 与 ETA 写回原样保存。`pendingFromDisplay` 继续剥掉展示专用字段。Hub 总览已读 `disp.Events` / `disp.ActiveEtas`，补 JSON 即可。Hub 表保持窄列，点行展开原因。Flutter Pro 卡用弱文案展示三段，影响最多 3 行。

备选：原因另开 Redis 键。否决，展示快照已是 Hub 与 App 的只读源。

### 6. 不升 MODEL_VERSION

只增加推理后解释，不改权重与特征维。旧展示没有原因时，Hub 与卡面先不画原因，等下一次写回补上。

## Risks / Trade-offs

- [infer 变慢] → 每叶最多 32 次重推；只重推当前叶，不重跑全叶出口。若写回超时，先保证数字出口，原因失败记日志。
- [抽掉 lastStart 后语义变成回退] → 文案写明抽掉的是哪一条；排序仍按差值。
- [差值全接近 0] → 仍给出往常与结论；影响列表可少于「看起来很有影响」的预期。
- [Hub / Flutter / Python 发版不齐] → 旧端忽略新字段；要看见原因必须三端都更新，Hub 静态页随 Go voice。
- [原因计算拖垮 CUD 写回] → 监控 deliver 耗时；本变更不把 leave-one-out 改成异步，以免展示数字与原因不是同一窗。

## Migration Plan

1. 先发 `python-prediction`，infer/deliver 开始带原因。
2. 再发 Go voice，写回展示并让 Hub 总览展开原因。
3. 再发 Flutter，Pro 卡展示同一份原因。
4. 对目标宝宝做一次快照刷新或 CUD 写回，换上带原因的展示。
5. 回滚按相反顺序；旧进程忽略新字段，展示数字不受影响。

## Open Questions

无。差值认定、前三展示、Hub 与 Pro 卡范围都已确认。
