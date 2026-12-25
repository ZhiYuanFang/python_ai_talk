# Design

## Context

见 `proposal.md` 的 Why。当前 `python-prediction` 仅 `/v1/health`（`prediction/main.py`）；talk 的 `speak_predict` 只按 `deviceNo` 调 Go 内部 imminent/active-eta，再走近 7 日本地算法。Go 尚未调用本服务。骨架规格禁止模型业务 API。history filter 的 limit 上限为 500；v2/list 的 `pageSize` 上限为 100，且传 `limit` 时 page 固定为 1。最近 30 条非预约须走 `GET /device/history/api/v2/list` 的 `page`+`pageSize`，再按事件目录去掉预约。列表行不含 `isAppointment`。Go 侧将把基础轨与 Pro 轨的待办、叫醒、去重和限流分开；本仓只提供 Pro 计算，talk 只按 `wxId` 向 Go 取当前选用轨。

## Goals / Non-Goals

**Goals:**
- 按宝宝训练/推理/样本落盘；Go 拉推理结果写 Pro Redis。
- 样本窗口：按发生时刻最近 30 条非预约，排除预约。
- 首训门槛：非预约历史不少于 30 条。
- talk 预测问答把 `wxId` 传给 Go，由 Go 按已存选用选轨。
- 镜像可装 sklearn，禁止 torch/chroma。

**Non-Goals:**
- 不在本仓写 Go Redis、不改 Flutter UI。
- 不用深度网络；不把预约事件纳入间隔模型。
- 不让 Flutter 直连 `python-prediction`。
- talk 不查 cash 权益，也不自行判断该 wx 是否选用 Pro。
- 不在本仓实现去重、限流、Live Activity 或切换补发。

## Decisions

1. **轻量 sklearn，按 `deviceNo` 落盘**  
   用 `HistGradientBoostingRegressor`（或同级树模型）预测间隔/下次时刻。理由：CPU、小样本、可解释。备选深度序列模型会撑破轻量镜像，否决。

2. **样本：最近 30 条非预约、走既有列表接口**  
   训练与推理 MUST 只使用该宝宝按 `start_time` 新到旧、去掉预约后的最近 30 条非预约历史，跨事件合计。计数门槛是非预约合计不少于 30 条。拉取 MUST 使用既有 history API，优先 `GET /device/history/api/v2/list` 的 `page`+`pageSize`；MUST NOT 传 `limit` 当全量源（传 limit 会把 page 固定为 1）；MUST NOT 把 `GET /device/history/api/filter` 当作全量样本源（limit 上限 500）。列表行不含预约标志，MUST 经事件目录解析 `isAppointment`。预约很多时继续翻页，直到凑满 30 条非预约或历史耗尽。`feeding-day-stats` 含预约且最多 31 个闭合日，MUST NOT 单独充当样本或 30 条判定。样本读取属于与基础轨共享的历史事实；模型输出只进入 Pro 轨。训练/推理窗固定为当时最近 30 条非预约。磁盘可保留模型与新增计数，每次训推仍以当时最近 30 条为准。

3. **训练阈值：首训立即；增量满 30 条先推理、后台静默重训**  
   非预约不少于 30 条时立即用当时最近 30 条 fit，首训完成前不得给出间隔模型 `nextAt`。其后每次 CUD 再用**当前已发布模型**按当时最近 30 条 infer 并返回；`new_non_appt_since_train < 30` 不重训。新增计数只计新建的非预约记录；修改/删除仍立即 infer，但不加计数。满 30 条时该次 HTTP 仍先 infer 返回，同时启动该宝宝后台 retrain，MUST NOT 等 retrain 结束才返回下一次预计，也 MUST NOT 阻塞日常 history 写入、提醒或锁屏。retrain 写旁路文件，成功后原子替换当前模型；失败保留旧模型且计数保持 `>= 30`。同一宝宝同时只跑一趟增量重训。retrain 成功后 MUST NOT 立刻再 infer，也 MUST NOT 要求 Go 因此重写 Pro 待办；新模型在下一次 infer 生效。若 retrain 期间又新增了非预约记录，成功替换后计数记为开训快照之后新增的条数。理由：下一次预计不能被 fit 卡住；新权重允许晚到下一条喂养记录再生效。

4. **Go 为唯一 Pro 写入方**  
   prediction 只返回 JSON（事件预测 + `alerts`）。理由：与「Pro imminent Go 权威」一致，避免双写 Redis。CUD 后 Go 立刻作废旧 Pro 待办；推理失败保持空，MUST NOT 回填基础结果。prediction 不可用时，基础轨 PUT 与基础问答仍走 Go 基础键。

5. **选轨放在 Go GET，talk 只传 `wxId`**  
   talk 不查 cash 权益。带正 `wxId` 时 Go 读该 wx 已存选用（默认基础；Pro 失效则基础）。无 `wxId` 默认基础轨。选用 Pro 但 Pro 待办为空时，Go 返回空列表，talk MUST NOT 改向基础轨取数冒充 Pro。理由：推送与语音都没有 App 选用声明，权威在 Go 持久化记录。

6. **预约**  
   预约根继续走既有 appointment-next；间隔模型不输出预约 `nextAt`。Go 写 Pro 待办时合并约定项，talk 对预约仍走约定接口。

7. **内部路径（实现可微调，契约不变）**  
   - `POST /v1/internal/train`、`POST /v1/internal/infer`；CUD 通知可由 infer 同时维护新增计数，不必再把全量样本追加进训练窗  
   - 均需内部密钥，与现有 Go→Python 内部调用习惯对齐。

8. **告警**  
   推理根据预测窗与历史偏差产出 `level/eventId/code/message`。客户端只负责展示，不在本仓做 UI。告警不进入本仓推送路径。

9. **卷**  
   Compose 为 prediction 挂载可写目录（如 `/data/predict-models`），gitignore 宝宝文件。

## Risks / Trade-offs

- [小样本过拟合] → 不足 30 条拒绝首训；推理失败不编造 `nextAt`。  
- [CUD 风暴] → Go 侧按 deviceNo 合并重算；同一宝宝 infer 只读当前模型，增量 retrain 单飞且不阻塞 infer。  
- [重训与推理抢文件] → 推理只加载已发布模型；重训写旁路文件，成功后再替换。  
- [v2/list 分页次数] → 多数宝宝一页即可凑满最近 30 条非预约；预约夹杂较多时继续翻页，MUST NOT 用单次 limit 截断。  
- [sklearn 增大镜像] → 仍禁止 talk 重依赖；CI 分开打 prediction 镜像。  
- [Pro 空窗] → talk 对选用 Pro 的 wx 播报未就绪/走既有空结果路径，不改读基础时刻。

## Migration Plan

1. 先发 prediction 镜像与卷，健康检查保持。  
2. 再发 Go 调用、双轨 Redis、选用接口与按轨闸。  
3. 最后发 talk 传 `wxId`。  
回滚：停 Go 调用并让内部 GET 忽略 `wxId` 与选用，talk 不传 `wxId` 即回基础轨。

## Open Questions

- 无。首训与开通共用「非预约历史不少于 30 条」；训练与推理都围绕当时最近 30 条非预约。每新增 30 条非预约静默重训。30 条跨事件合计；修改/删除立即 infer 但不计新增。已有模型后若删除导致非预约不足 30 条，推理返回未就绪，MUST NOT 用基础亲和冒充。
