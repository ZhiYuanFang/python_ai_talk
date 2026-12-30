# Design

## Context

见 `proposal.md`。当前 `trainer.py` 用按宝宝一份 `SGDRegressor` + `partial_fit`，特征为最近 8 条混合槽、查询时刻、上海 20:00–6:00 夜间维，以及各叶最近用量/用时钉扎。`catalog.bucket_key` 在 `mergePredict=true` 且有子时把叶子并入根桶。`infer_online` 按桶出口；合并根不挂 expect。`service.py` 对 `create` 做增量学习，对改删/补记重建。Flutter Pro 页对非合并有子根在客户端挑最近子桶，对合并根只用根桶。Go 写回会剥掉合并根 expect。

## Goals / Non-Goals

**Goals:**

- 用 sklearn 树模型按宝宝重建，CUD 当次先训再推理。
- 去掉夜间打标和 8 条回看截断，只把非预约历史事实交给模型。
- Pro JSON / 写回 / pending 每个根一条；有子时 `nextAt` 用胜出子自己的时刻，并带 `leafEventId`。
- version 8 文件部署后作废并重建。

**Non-Goals:**

- 不改基础轨亲和与 Flutter 基础页对 `mergePredict` 的用法。
- 不改 30 条门槛、unix 秒闸、1 小时留旧时长、预约约定时刻。
- 不引入 torch，不编写测试文件。
- 不规定长觉或吃多之后 `nextAt` 必须后移。

## Decisions

1. **估计器改为 `HistGradientBoostingRegressor`**  
   时刻、用时、用量三头仍共用同一向量。每次首训或 CUD 用当时窗内样本 `fit`，不再 `partial_fit`。继续用小时尺度学时刻与用时，出口乘回秒。镜像只保留现有 sklearn。  
   备选：继续 SGD 只加特征。否决，线性头学不动昼夜分裂。  
   备选：RandomForest。否决，同样无 `partial_fit`，且直方提升在混合尺度表格特征上更合适。

2. **create / update / delete 一律当次近窗重建**  
   Go 仍可带新增载荷，但 Python 以当时 ML 窗为准重建，保证树模型看见含该条的最近最多 1000 条。`mutation=none` 仍只推理。重建在当次请求内完成，不改成后台任务。  
   备选：新增仍增量、只在改删重建。否决，树模型不能逐条更新，且用户已明确 CUD 都先重训。

3. **特征只留历史事实**  
   去掉 `_night_features` 与 20:00–6:00 判断。去掉 `FEATURE_LOOKBACK=8`，改为最近 `FEATURE_TAPE=32` 条混合非预约槽：事件 id、根 id、用量、用时、间隔、开始钟点、星期。查询叶子 id、该叶上次间隔、查询钟点/星期、距该叶上次发生已过时长、各用量用时叶最近已完成量仍保留。32 是向量容量，不是昼夜规则；昨夜 19 点长睡在典型日流水里仍能进槽，钉扎也保证最近量不丢。  
   备选：把 1000 条全部铺进向量。否决，维数过大且 CUD 重建变慢。  
   备选：只留钉扎、去掉回看槽。否决，模型还需要看到多条先后次序与钟点。

4. **学习与推理按叶子，出口按根**  
   有子时，时刻/用时/用量都按叶子 id 学习与推理，不再把合并根当成学习桶。无子的根按根 id 自己学习。推理先得到各已发生叶子的未来 `nextAt`，再按根取最早者；并列时取较小 `leafEventId`。根条目：`eventId` 为根 id，`nextAt`/`lastStart`/expect 来自胜出子，`leafEventId` 标出该子。`title` 用根名，便于预测页卡面。Pro 代码不再读 `mergePredict`。  
   备选：继续让 Flutter 挑最近子桶。否决，用户要求机器按根返回，效果与预测页一致。  
   备选：根 `nextAt` 另训一个根头。否决，用户锁定根时刻等于胜出子自己的预测时刻。

5. **Go / Flutter / 问答跟着根条目走**  
   Go 写回按根 `eventId` 做 1 小时裁定，保留 `leafEventId` 与 expect，不再因合并剥 expect。pending 也按根。Flutter Pro 覆盖层直接用快照里的根条目，展示胜出子名与 expect。`speak_predict` 问根时匹配根 `eventId`，问子时匹配 `leafEventId`。基础轨与目录 `mergePredict` 不动。

6. **模型版本升到 9**  
   `MODEL_VERSION=9`，`is_online_model` 只接受 9。version 8 走现有 legacy 重建与 status。特征长度仍写入模型，长度不符当次重建。

## Risks / Trade-offs

- [每次 CUD 重建 1000 条 × 三头，请求变慢] → 直方提升在 1000 行表格上通常可接受；超时则 Go 仍按失败清空 Pro，不回填基础轨。  
- [32 条仍可能挤掉更早记录] → 钉扎保住各叶最近量；32 覆盖典型一日流水。若上线后仍丢关键次序，再加长 tape，不恢复夜间窗。  
- [树模型小样本抖动] → 门槛仍 30 条；给不出合法未来 unix 秒则省略，不补亲和。  
- [Go/Flutter 未同时发版时，旧客户端看不到 `leafEventId`] → 先发 prediction 与 Go 写回，再发 Flutter；旧页若仍按子桶找结果，合并根以外的 Pro 卡会空，需按发布顺序做。  
- [1 小时留旧按根后，胜出子可能在宽限内切换] → 未满 1 小时仍留旧 `nextAt`；新发生立即作废。宽限内换子属于现有留旧语义，不另开规则。

## Migration Plan

1. 部署 `python-prediction` version 9。满 30 条的宝宝在下次 train/infer/deliver 重建。  
2. 发版 Go 写回，按根消费 JSON，保留 expect 与 `leafEventId`。  
3. 发版 Flutter Pro 页与 talk 问答匹配。  
4. 回滚：恢复旧镜像后，version 9 文件会被旧代码视为非当前版本并重建；Go/Flutter 需同步回到按桶消费。

## Open Questions

无。树模型、CUD 重建、去掉夜间与 8 回看、Pro 忽略 `mergePredict`、根时刻用胜出子、并列取较小叶子 id，均已锁定。
