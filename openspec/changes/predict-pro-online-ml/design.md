# Design

## Context

见 `proposal.md`。当前 `prediction/` 按 `deviceNo` 落盘，但学习按 Flutter 预测桶、每桶至多 30 条，拟合 `HistGradientBoostingRegressor`（无 `partial_fit`）。CUD 后只拿旧模型推理；`createdNonAppointment=true` 只加计数，满 30 条才后台整模重训。单桶不够 4 行则走本服务亲和（钟点、半衰期、直方图、漏记追赶）。`infer` 每次 `fetch_all_history_pages` 拉全量史。Go 推理超时按现网约 20s。镜像已有 sklearn 1.5，禁止 torch。主规格仍含骨架「不含模型 API」；完整 Pro 口径在未归档的 `predict-pro-ml-rail` / `predict-pro-bucket-ml` / `predict-voice-wxid`。

## Goals / Non-Goals

**Goals:**
- 一宝宝一个可 `partial_fit` 的在线模型；混合历史进特征，今日桶只约束出口。
- 首训/改删重建最多近 100 条非预约；新增只学尚未吸收的记录。
- 学习完成后同一次请求用新模型推理；Pro 不用亲和冒充。

**Non-Goals:**
- 不改 Flutter 基础轨亲和，不让 prediction 写 Redis。
- 不引入 torch / 深度序列网。
- 不把预约纳入在线模型。
- 本仓不实现 Go CUD 字段，只约定契约；兄弟仓同名变更跟进。

## Decisions

1. **估计器：sklearn `MLPRegressor.partial_fit`，按宝宝一份**  
   间隔头与非合并用量/用时头共用同一套混合特征，权重分头存放。备选 `SGDRegressor` 更稳但交叉项弱；`HistGradientBoosting` 不能增量，否决。隐层保持小（如一层几十维），CPU 可在超时内完成单条更新与近 100 条重建。镜像继续只装 sklearn/numpy/joblib。

2. **混合特征，桶只做查询与出口**  
   状态取最近若干条非预约的事件 id、根/叶子、用量、用时、与上一条的间隔、上海时区的时刻与星期（编码，不是亲和钟点权重）。预测某出口桶时把该桶 id 拼进特征。合并根的间隔标签是「该根下任一叶子的下一次」；叶子用量/用时仍留在混合状态里。出口：`mergePredict` 根只给根级 `nextAt`，不挂 expect。训练与推理 MUST NOT 调用 `prediction/affinity.py`。

3. **监督信号在下一条记录到达时补齐**  
   新增一条非预约后：用该条发生时刻，给它所属出口桶补上「上次该桶 → 本次」的间隔标签并 `partial_fit`；用量或已结束用时到达时更新对应 expect 头。进行中计时在结束前不把空结束当用时标签。推理用更新后的头，对每个已有上次发生时刻的出口桶给出间隔；`nextAt = lastStart + interval`。间隔非正或头尚未更新则省略该桶。

4. **内部契约用 `mutation` 三分**  
   `POST /v1/internal/infer` 增加 `mutation`：`create` | `rebuild` | `none`。兼容：仅当旧字段 `createdNonAppointment=true` 且未传 `mutation` 时视为 `create`。`none` 只推理。缺 `mutation` 且非新增 MUST NOT 默认重建（否则只读刷新会误重建）。改删/补记必须由 Go 传 `rebuild`。`POST /v1/internal/train` 保留为显式首训/重建入口。

5. **拉史策略**  
   列表仍走 `GET /device/history/api/v2/list` 的 `page`+`pageSize`，MUST NOT 传 `limit`。门槛「非预约合计 ≥ 30」从新到旧翻页，凑满 30 条非预约即可停。首训与重建从新到旧凑最多 100 条非预约后按时间正序拟合。新增路径只翻到 meta 里的 `lastLearnedHistoryId`，把未见过的非预约按时间正序逐条学习；MUST NOT 为新增再裁成 100 条。若未见记录的发生时刻早于已学最后一条，视为补记，升级为重建。只读推理可为构造当前特征翻最近页，MUST NOT 因此 `partial_fit`。

6. **改删重建不可反学习**  
   MLP 无法从权重里撤回已学样本。修改、删除、补记一律用当时近 100 条非预约重新 `fit`，原子替换模型与 `lastLearnedHistoryId`。重建完成前不得把旧模型当作本次最终 Pro 结果。同一宝宝 `device_lock` 串行学习与推理。

7. **未就绪与有把握**  
   无模型或非预约合计 < 30：`ready=false`，空 `events`。有模型后某桶给不出正 `nextAt` 则省略该桶。非合并 expect：对应头给出正数才挂；挂不上就不挂，不用亲和补。进行中非合并 ETA：有正预计用时才写 `expectEndAt`。告警仍用 `level/eventId/code/message`；`medianSec` 改为该桶已观察间隔的中位数（状态统计，不是亲和）。生日半衰期接口本变更 Pro 推理不再读取。

8. **旧模型作废**  
   磁盘上 `version < 3` 的按桶 HistGradientBoosting 文件视为无在线模型，下次开通/infer 在满 30 条时按近 100 条首训。到期可保留文件；再开通可复用 version 3，或按当时近 100 条重建。

9. **talk**  
   仍只传 `wxId` 读 Go。选用 Pro 时空格子保持空；近 7 日兜底 MUST NOT 称为 Pro 预测（现有 `speak_predict` 提示已约束，实现时核对空 Pro 不改读基础轨）。

## Risks / Trade-offs

- [MLP 小样本抖动] → 满 30 条才首训；给不出正间隔则省略该桶，不编造。  
- [在线漂移] → 改删强制近 100 条重建；补记时刻倒序也重建。  
- [CUD 与 20s 超时] → 新增只拉增量页并单条 `partial_fit`；重建最多 100 条，禁止每次拉全量史。  
- [Go 未传 rebuild] → 契约 BREAKING；未升级时改删不会更新权重。发布顺序：先 prediction，再 Go。  
- [旧按桶文件] → 加载时按 version 丢弃并首训。  
- [归档顺序] → 先归档 ml-rail、bucket-ml、voice-wxid，再归档本变更；实现阶段若主规格仍是骨架，MUST 写成在线学习口径。

## Migration Plan

1. 先发 prediction 镜像与卷（新 `mutation`、旧 `createdNonAppointment` 兼容新增）。  
2. 再发 Go：CUD 区分 `create`/`rebuild`，只读 infer 传 `none`。  
3. talk 无需改选轨。  
回滚：恢复按桶 HistGradientBoosting 与亲和回落；Go 回到 `createdNonAppointment`。旧 version 2 文件可留盘但本变更运行时不加载。

归档时若走合并 delta，主规格 MUST 去掉按桶 30 条、亲和回落、满 30 条后台重训，以及「最近 30 条」类内部契约标题。

## Open Questions

- 无。估计器定为 sklearn MLP 的 `partial_fit`；补记按重建；新增路径不设 100 条上限。
