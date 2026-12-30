# prediction

## Purpose

预测问答、算法兜底、预测维度合并与 python-prediction 按宝宝在线学习的行为规格。 Predict next/active channels and per-baby online ML.

<!-- migrated-from: intent-predict-algo-fallback, intent-predict-qa, predict-ask-aspect, predict-go-before-interval -->

## Requirements

### Requirement: Predict cold path SHALL use fixed seven-day history for local algorithm

When the predict speak path cannot answer from Go active-eta or imminent anchors, for a non-appointment event the system SHALL load approximately the last seven Shanghai calendar days of history (aligned with Flutter prediction range) and run a local prediction tool whose outputs MAY include median interval, nextAt, expected duration, and expected amount. The algorithm window MUST NOT be driven by the user utterance TIME resolution. User TIME MUST NOT change the seven-day.

#### Scenario: Algorithm ignores utterance day words

- **WHEN** 用户问「这两天大概隔多久喂一次」且进入算法兜底且事件非预约
- **THEN** 系统 SHALL 以近 7 日史为算法输入
- **AND** MUST NOT 仅用「这两天」物化窗作为算法拉史上界

### Requirement: Predict cold path SHALL inject context history only when utterance needs it

On the cold path, the system MUST NOT always fetch context history for the LLM. When the utterance is a pure next-when / remain-style question without day-word, near-term, or pattern/comparative cues, the answering LLM MUST receive the original utterance and tool/appointment JSON only (compact history omitted). When the utterance includes such cues (day words, 最近/这两天, 隔多久/规律/比上次, or equivalent), the system SHALL resolve a context time window using the same TIME methods as.

#### Scenario: Pure next-when skips context history

- **WHEN** 用户问「下一次配方奶是什么时候」类且进入算法兜底且工具样本足够
- **THEN** 系统 MUST NOT 仅为该问再拉语境史注入 LLM
- **AND** SHALL 以原话 + 工具 JSON 调用 LLM（或等价终答）
- **AND** 算法轨仍 MUST 使用固定近 7 日（非预约）

#### Scenario: Context window feeds LLM not algorithm

- **WHEN** 用户原话含可解析相对时间或规律/近况线索且进入预测兜底
- **THEN** 系统 SHALL 用与查史相同的 TIME 路径得到语境窗并拉史
- **AND** SHALL 以共享紧凑史拼法注入 LLM 提示
- **AND** 算法轨仍 MUST 使用固定近 7 日（非预约）

### Requirement: Context history for LLM SHALL be scoped to spoken events only

When context history is injected for predict cold-path LLM, the fetched records MUST be limited to the spoken/matched catalog event(s): a leaf event uses only that eventId; a parent event uses only descendant leaves of that parent. The system MUST NOT expand to all sibling leaves under the catalog root solely because the algorithm rail uses root-scoped history. Device-wide unfiltered history in the time window MUST NOT be injected.

#### Scenario: Formula leaf does not pull sibling feeding leaves

- **WHEN** 用户问配方奶且语境史闸门命中、命中事件为配方奶叶
- **THEN** 注入 LLM 的紧凑史 MUST 仅含该事件（配方奶）记录
- **AND** MUST NOT 因同属喂养根而附带母乳/辅食等兄弟叶记录

### Requirement: Cold-path final answer SHALL be LLM grounded on tools and optional history

When algorithm or appointment outputs are sufficient, the cold-path user-facing answer MUST be produced by an LLM call that receives the original utterance, the tool/appointment JSON, and compact context history only when the context-history gate above requires it. The system prompt MUST require Chinese reasoning and MUST forbid inventing numeric predictions not present in the injected tool or (when present) history evidence. On intent SSE paths the LLM call MUST use.

#### Scenario: Grounded interval answer

- **WHEN** 工具给出合法 interval/nextAt 且样本足够
- **THEN** 终答 MUST 经 LLM 结合原话与注入块生成
- **AND** MUST NOT 在无工具/史证据时编造具体间隔分钟数

### Requirement: Insufficient samples or missing appointment MUST degrade without inventing

For non-appointment events, when the local tool lacks sufficient samples (aligned with Flutter minimum sample rules), the system MUST return a Chinese message that data is too little to predict and MUST NOT call the answering LLM solely to invent numbers. For appointment roots, when nextAt is missing or unusable, the system MUST return a clear no-appointment-time style message and MUST NOT fabricate nextAt via interval algorithm.

#### Scenario: Too few samples

- **WHEN** 近 7 日有效间隔样本不足算法门槛
- **THEN** 系统 MUST 直接表达数据量太少无法预测
- **AND** MUST NOT 为此编造间隔或 nextAt

#### Scenario: Appointment without nextAt

- **WHEN** 命中事件 `isAppointment=true` 且约定 nextAt 无效（如 0）
- **THEN** 系统 MUST 明确无下次约定类语义
- **AND** MUST NOT 用喂养间隔算法冒充预约时间

### Requirement: Appointment events SHALL bypass interval algorithm by event field

is_appointment` = 1), the cold path MUST obtain nextAt from the device appointment-next API with that **same eventId** (twin internal GET aligned with App appointment/next) and MUST NOT compute nextAt from seven-day interval medians. The system MUST NOT treat a non-appointment event as appointment merely because its catalog root or a sibling under the same root is marked appointment.

#### Scenario: Vaccine next time uses appointment nextAt

- **WHEN** 用户询问预约类事件下次时间且该事件 `isAppointment=true`
- **THEN** 系统 SHALL 使用 appointment nextAt（eventId=该事件）作为工具侧锚点
- **AND** MUST NOT 仅用近 7 日历史间隔推算该预约 nextAt

#### Scenario: Non-appointment leaf under shared root uses interval path

- **WHEN** 用户询问日常事件（如配方奶）且该事件 `isAppointment=false`，即使同根下另有预约叶
- **THEN** 系统 MUST NOT 走预约约定降级文案
- **AND** SHALL 按非预约冷路径（Go miss 后近 7 日算法 ± LLM）处理

### Requirement: Algorithm snapshot SHALL use Redis with TTL and CUD invalidation

The system SHALL cache per-device local algorithm (and appointment) tool snapshots in Redis with TTL of 10 minutes. On successful create/update/delete (and history-mutating end) persistence for that device, the system MUST delete the device snapshot key. Snapshot hits MUST skip re-fetching seven-day history for recomputation and MUST skip re-running the interval tool, but MUST NOT skip the answering LLM when a cold-path LLM answer is required. The snapshot MUST NOT be.

#### Scenario: Repeat predict reuses snapshot

- **WHEN** 同一 device 在 TTL 内连续进入算法兜底且无 CUD 落库
- **THEN** 系统 SHALL 可复用 Redis 快照中的工具数字
- **AND** MUST NOT 仅为重复问题再次拉取近 7 日并重算间隔

#### Scenario: CUD clears snapshot

- **WHEN** 该 device 意图 create/update/delete（或改史 end）落库成功
- **THEN** 系统 MUST 删除该 device 的预测算法 Redis 快照
---

### Requirement: Predict dimensions SHALL be resolved via TYPE LLM or type-cue flywheel

Classification of `predict` / `predict_channel` / `time_answer` SHALL be produced by the TYPE keyword flywheel hit or the TYPE small LLM (including `need_confirm` and `keywords` per existing TYPE flywheel rules). The system MUST NOT use local keyword/regex tables as the primary authority to map utterances to `predict_channel` or `time_answer`, or to force「多久」into `history` when the adopted TYPE result is `predict`. 预测维 MUST 由类型飞轮或 TYPE LLM 判定； MUST NOT 以本地词表作为.

#### Scenario: Flywheel hit skips TYPE LLM

- **WHEN** 段原文命中 `feeding_type_cues` 且 payload 含合法 predict 与两维
- **THEN** 系统 MUST 采用该 payload，且 MUST NOT 仅为判定这两维再跑 TYPE LLM

#### Scenario: Cold path LLM emits both dimensions

- **WHEN** 类型飞轮未命中且走 TYPE LLM
- **THEN** 模型输出 MUST 可携带 `predict_channel` 与 `time_answer`；采用 `predict` 后写入飞轮的 keywords 载荷 MUST 含这两维

### Requirement: speak_predict SHALL answer from Go predict stores by channel

When `target_type` is `predict` (or read with `read_source=predict`), the intent graph SHALL route to a predict speak path. Active/next MUST load Go ETA/imminent and match by event id. Positive `wxId` MUST be sent on both GETs. talk MUST NOT switch rails by Pro entitlement. Missing `wxId` MUST read the basic rail. Empty Pro pending MUST NOT be filled from the basic rail. Appointment events MUST use appointment-next. Pro expect fields MUST come from the Pro item, not the basic rail.

#### Scenario: Active remain before deadline

- **WHEN** `predict_channel=active`、`time_answer=remain`、匹配到 `expectEndAt` 且当前时间未晚于该锚点
- **THEN** 对用户文案 MUST 表达剩余时长语义（相对时间）

#### Scenario: Remain overdue copy

- **WHEN** `time_answer=remain` 且当前时间严格晚于所用锚点（`expectEndAt` 或 `nextAt`）且走 Go 模板路径
- **THEN** 文案 MUST 含「已经过了预计时间」

#### Scenario: Clock answer

- **WHEN** `time_answer=clock` 且 Go 锚点有效
- **THEN** 文案 MUST 含「预计约」与墙钟时刻语义（HH:mm）

#### Scenario: Go miss enters algorithm fallback

- **WHEN** 对应 channel 的 GET 失败或无匹配项且事件非仅依赖预约约定失败
- **THEN** 系统 MUST 进入本地算法（及语境史 + LLM）兜底路径
- **AND** MUST NOT 仅因缺失 Go 预测数据而输出「上一次」加「用时」类查史完成句
- **AND** MUST NOT 在仍可跑算法兜底时仅以「暂时估不准」结束（样本不足等算法降级除外）

#### Scenario: 选用 Pro 的 wx 读 Pro 锚点

- **WHEN** 预测问答请求带正 `wxId`，Go 因该 wx 当前选用为 Pro 且权益有效而返回 Pro 轨 `nextAt`
- **THEN** 播报 MUST 使用该 Pro 锚点
- **AND** MUST NOT 改用基础轨同一事件的 `nextAt`

#### Scenario: 有 Pro 权益但未选用仍读基础轨

- **WHEN** 请求带正 `wxId`，该 wx 持有有效 Pro，但 Go 按已存选用返回基础轨 `nextAt`
- **THEN** 播报 MUST 使用该基础轨锚点
- **AND** talk MUST NOT 因 catalog 已开通而改用 Pro 时刻

#### Scenario: 选用 Pro 但 Pro 待办为空

- **WHEN** 请求带正 `wxId`，Go 因该 wx 当前选用为 Pro 返回空 imminent 列表
- **THEN** talk MUST NOT 改请求不带 `wxId` 的基础轨 GET 来填补该次播报
- **AND** MUST 按既有空结果/算法兜底路径处理，且 MUST NOT 把基础 `nextAt` 说成 Pro 预测

#### Scenario: 选用 Pro 时进行中结束来自 Pro ETA

- **WHEN** 请求带正 `wxId` 且该 wx 当前选用为 Pro，active-eta 命中项含正 `expectEndAt`
- **THEN** 剩余时长播报 MUST 使用该 Pro `expectEndAt`
- **AND** MUST NOT 改读基础 active-eta

### Requirement: 预测问答收归 read 轨

预测类问答（进行中 ETA、下次 imminent）MUST 在顶层意图轨为 `read` 时，经 R 内 `source=predict` 处理。系统 MUST NOT 再将 `predict` 作为与 create/read 平级的顶层 `target_type`。`predict_channel`（active|next）与 `time_answer`（clock|remain）MUST 仍分维存储，仅在 source=predict 时有效。

#### Scenario: 还有多久醒来
- **WHEN** 用户说「大概还有多久醒来」且判为 read + source=predict
- **THEN** predict_channel SHALL 为 active，time_answer SHALL 为 remain
- **AND** 系统 MUST NOT 以顶层 history/predict 枚举互抢主轨

### Requirement: 预测两维经独立飞轮解析

当目标为 read 且 read_source=predict（或遗留顶层 predict）时，系统 SHALL 通过独立预测维解析（整段飞轮优先，其次预测维小 LLM）得到 predict_channel 与 time_answer，MUST NOT 仅依赖 OP 轨分类 LLM 作为唯一来源。两维非法时 SHALL 需确认或降级，MUST NOT 静默进入半残预测播报。

#### Scenario: 飞轮未命中则预测维 LLM
- **WHEN** 用户说「还有多久醒来」且预测飞轮未命中
- **THEN** 系统 SHALL 可调用预测维小 LLM 补齐 channel 与 time_answer
- **AND** 成功采用后 SHALL 以整段原文回写预测飞轮

#### Scenario: 禁止回落上一次用时
- **WHEN** 预测播报失败或无匹配 ETA/imminent
- **THEN** 系统 MUST NOT 念「上一次…用时」类查史话术作为预测答

### Requirement: 下一次类问句进 R·predict

当用户询问下一次/下次喂养或护理事件「是什么时候」或「还有多久」类预期时，系统 SHALL 判定为 read 且 read_source=predict（并补齐合法 predict_channel 与 time_answer），MUST NOT 落入查史 record 播报「上一次…」。

#### Scenario: 下一次喂养是什么时候
- **WHEN** 用户输入「下一次喂养是什么时候」且无强制覆盖的确认态
- **THEN** 系统 SHALL 采用 read + read_source=predict
- **AND** SHALL 走预测播报路径（如 next 通道）
- **AND** MUST NOT 以查史点查模板回答「上一次喂养…」

### Requirement: OP 提示须区分下次与上次

OP 轨小 LLM 的系统约束 SHALL 明示：「下一次/下次…什么时候」归 predict；「上一次/上次/睡了多久了」归 record；禁止仅因「什么时候」判 record。

#### Scenario: 提示词含下次示例
- **WHEN** 系统组装 OP 轨 system 提示
- **THEN** 提示中 SHALL 包含下一次类 → predict 的纠偏说明

### Requirement: Amount and duration aspects SHALL skip the clock template

When `read_source` is `predict` and `predict_aspect` is `amount` or `duration`, `speak_predict` MUST NOT answer with the Go active-eta or imminent clock/remain template, even if a matching `expectEndAt` or `nextAt` exists. Those turns MUST enter the existing cold path (local algorithm or appointment snapshot, then the predict fallback LLM). The fallback prompt MUST tell the model to answer the asked aspect and MUST NOT switch the answer to a clock time. When.

#### Scenario: Formula amount does not speak next clock

- **WHEN** 「这次配方奶要吃多少」已定为 `predict_aspect=amount`，且 imminent 里存在该事件的 `nextAt`
- **THEN** 回答 MUST NOT 使用「预计约 HH:mm 开始」模板，MUST 进入冷路径并按用量回答

#### Scenario: When-question still uses the hot path

- **WHEN** `predict_aspect=when` 且 Go 锚点匹配成功
- **THEN** 播报 MUST 仍用现有 clock/remain 模板，MUST NOT 改走用量或用时
---

### Requirement: Predict SHALL carry a separate ask aspect

When `read_source` is `predict`, the intent result MUST include `predict_aspect` of `when`, `amount`, or `duration`, stored separately from `predict_channel` and `time_answer`. `time_answer` MUST be `clock` or `remain` only when `predict_aspect` is `when`. When `predict_aspect` is `amount` or `duration`, `time_answer` MUST be empty. `predict_channel` MUST still be `active` or `next`. Utterances about the last completed record (上次 / 上一次, including how much was eaten or how.

#### Scenario: Upcoming formula amount

- **WHEN** 用户说「这次配方奶要吃多少」且事件能对齐到配方奶
- **THEN** `read_source` MUST 为 `predict`，`predict_channel` MUST 为 `next`，`predict_aspect` MUST 为 `amount`，`time_answer` MUST 为空

#### Scenario: Upcoming duration

- **WHEN** 用户问即将发生的这一次大概要持续多久（如「这次要睡多久」）且已判为预测
- **THEN** `predict_aspect` MUST 为 `duration`，`time_answer` MUST 为空

#### Scenario: When-question keeps clock or remain

- **WHEN** 用户问下一次几点或还有多久，且已判为预测
- **THEN** `predict_aspect` MUST 为 `when`，`time_answer` MUST 为 `clock` 或 `remain`

#### Scenario: Last record stays history

- **WHEN** 用户问「上次吃了多少」或「睡了多久」这类已发生记录
- **THEN** `read_source` MUST 为 `record`，MUST NOT 写成预测用量或预测用时

### Requirement: Unsure predict confirm SHALL follow the ask aspect

When a predict turn sets `need_confirm` and does not execute, the confirm sentence MUST follow `predict_aspect`: amount asks whether the user wants the expected amount, duration asks whether the user wants how long it will last, `when`+`remain` asks how much longer, and `when`+`clock` asks about the clock time. The confirm sentence MUST NOT ask「大概还要多久」for an amount or duration aspect. A predict turn with an illegal or empty aspect MUST set `need_confirm` and MUST NOT.

#### Scenario: Amount confirm

- **WHEN** 预测轨 `predict_aspect=amount` 且 `need_confirm` 为真
- **THEN** 确认句 MUST 体现「要多少」，MUST NOT 问「大概还要多久」

#### Scenario: Duration confirm

- **WHEN** 预测轨 `predict_aspect=duration` 且 `need_confirm` 为真
- **THEN** 确认句 MUST 体现「大概要持续多久」，MUST NOT 问成距离开始还有多久

### Requirement: Legacy predict cues without aspect SHALL read as when

When a predict flywheel hit has no `predict_aspect`, the system MUST treat it as `when` and MUST keep the stored `predict_channel` and `time_answer`. New flywheel writes for a confident predict turn MUST store `predict_aspect` together with the channel and, when aspect is `when`, the time answer.

没有 `predict_aspect` 的旧预测飞轮 MUST 按何时读取。

#### Scenario: Old cue

- **WHEN** 预测飞轮命中一条没有 `predict_aspect` 的载荷，且 channel 与 time_answer 合法
- **THEN** 系统 MUST 按 `predict_aspect=when` 继续，MUST NOT 改判成用量或用时

### Requirement: Algorithm snapshot SHALL keep both amount and duration

When the local prediction tool has enough samples for expected amount and expected duration, the tool result MUST include both values. The speaker MUST use only the value selected by `predict_aspect`. If the selected value is missing, the reply MUST say that value cannot be estimated and MUST NOT substitute the other value or a last-record duration sentence.

样本够时预计用量和预计用时 MUST 都留下。问哪一格就只念哪一个数。

#### Scenario: Both metrics present

- **WHEN** 冷路径样本同时够用量和用时，且本轮 `predict_aspect=amount`
- **THEN** 工具结果 MUST 仍带预计用时，对外回答 MUST 依据预计用量，MUST NOT 改念用时

#### Scenario: Asked metric missing

- **WHEN** `predict_aspect=amount` 但预计用量不可用
- **THEN** 回答 MUST 说明用量估不出，MUST NOT 改念预计用时或「上一次用时」
---

### Requirement: 预测先读 Go 的本轮格子

当预测通道为 `next` 或 `active`，且不是预约事件时，系统 MUST 先请求 Go：`next` 使用 imminent/pending，`active` 使用 active-eta。系统 MUST 按事件 id 匹配条目，并只读取本轮格子对应的数：何时用 `nextAt` 或 `expectEndAt`，用时用预计时长，用量用预计用量。该格有有效数字时，系统 MUST 用这个数播报，且 MUST NOT 再拉取近 7 日历史。请求带正 `wxId` 时，Go 读 MUST 带该 `wxId`，以便命中该 wx 当前已存选用轨的格子。talk MUST NOT 自行按 Pro 权益选轨。选用 Pro 且该轨格子为空时，MUST NOT 改读基础轨格子。预约事件 MUST 仍走约定接口。

#### Scenario: 这次要睡多久命中预计时长

- **WHEN** 用户说「这次要睡多久」，通道为 `next`，且 imminent 中睡眠条目带有预计时长
- **THEN** 系统用该预计时长回答，且不调用近 7 日间隔算法

#### Scenario: 何时仍用模板

- **WHEN** 用户问下一次何时，且 Go 返回了 `nextAt` 或 `expectEndAt`
- **THEN** 系统仍用现有时间点模板播报

#### Scenario: 选用 Pro 时格子来自 Pro 轨

- **WHEN** 请求 `wxId` 对应 wx 当前选用 Pro，且 Pro imminent 条目含预计时长
- **THEN** 用时回答 MUST 使用该 Pro 预计时长
- **AND** MUST NOT 改读基础轨时长

### Requirement: Go 这一格没有时走间隔算法

Go 接口失败、没有匹配条目，或匹配条目上没有本轮格子的数时，系统 MUST 使用现有近 7 日间隔算法。系统 MUST NOT 用同一条上另一种数代替所问的格子。预约事件 MUST 仍走约定接口。当请求带正 `wxId` 且 Go 已按该 wx 选用返回 Pro 轨时，若 Pro 格子缺少所问的数，系统 MUST NOT 改读基础轨格子；近 7 日兜底结果 MUST NOT 被说成 Pro 机器学习预测。

#### Scenario: 没有预计时长

- **WHEN** imminent 对上了睡眠，但该条目没有预计时长
- **THEN** 系统改走近 7 日间隔算法

#### Scenario: 还要多久不念总时长

- **WHEN** 用户问「还要多久」且 Go 给出了结束时间
- **THEN** 系统按剩余时间播报，不用预计总时长替换

#### Scenario: 选用 Pro 且 Pro 用时格为空

- **WHEN** 请求带正 `wxId`，Go 按选用返回 Pro imminent，该条无预计时长，用户问这次要睡多久
- **THEN** 系统 MUST NOT 改读基础轨预计时长
- **AND** MUST NOT 把随后近 7 日结果称为 Pro 预测

### Requirement: Go 命中不写入间隔快照

使用 Go 返回的数完成本轮预测时，系统 MUST NOT 把该结果写入间隔算法快照。间隔快照 MUST 仍只在本地算法成功时写入。

#### Scenario: 用 Go 时长回答

- **WHEN** 本轮用时来自 Go 的预计时长
- **THEN** 间隔算法快照不被这次结果覆盖
---

### Requirement: python-prediction 独立服务进程

本仓 SHALL 提供独立微服务 `python-prediction`，其应用代码位于仓库根下 `prediction/` 包，入口可由 `uvicorn prediction.main:app` 启动。该服务 MUST NOT 与 `app/`（python-ai-talk）共享同一进程。

#### Scenario: 独立入口存在
- **WHEN** 运维或开发者检查仓库
- **THEN** 存在 `prediction/main.py`（或等价）可启动的 FastAPI 应用
- **AND** 现有 `app/main.py` 仍作为 python-ai-talk 入口保留

### Requirement: 健康检查标识服务名

`python-prediction` SHALL 提供 HTTP 健康检查接口，成功时返回 HTTP 200，且响应体中 MUST 包含标识本服务的字段（如 `"service": "python-prediction"`）。健康检查路径 MUST 与 Docker healthcheck 使用的路径一致（默认 `GET /v1/health`）。

#### Scenario: 健康检查成功
- **WHEN** 客户端请求 `GET /v1/health`（或 compose healthcheck 等价探测）
- **THEN** 响应 HTTP 200
- **AND** 响应表明服务为 `python-prediction` 且状态为健康

### Requirement: 监听端口 8001

`python-prediction` 容器内进程 SHALL 默认监听 `0.0.0.0:8001`。

#### Scenario: 容器内端口
- **WHEN** 服务以 Docker 默认命令启动
- **THEN** 健康检查可在容器内 `http://127.0.0.1:8001/v1/health` 探测成功

### Requirement: python-prediction SHALL 按宝宝在线学习

`python-prediction` MUST 按 `deviceNo` 隔离按宝宝模型。首训样本 MUST 为该宝宝去掉预约后按发生时刻最近最多 1000 条非预约历史，MUST 混合各事件，MUST NOT 按预测桶切开训练。预约 MUST NOT 进入学习样本。样本 MUST 从该宝宝 ML Redis 窗读取。`infer`/`train`/`status`/`deliver` MUST NOT 直写 Go Redis。`deliver` 在学习与推理成功后 MUST 返回预测 JSON。非预约合计不足 30 条时 MUST NOT 首训。首训与重建 MUST 使用全部混合非预约样本，MUST NOT 只保留夜间记录，MUST NOT 按 20:00 至次日 6:00 过滤或打标后再学习。

#### Scenario: 满 30 条用最多 100 条首训

- **WHEN** 宝宝非预约合计不少于 30 条且尚无在线模型
- **THEN** 系统 MUST 用当时最近最多 1000 条非预约完成首训
- **AND** MUST NOT 等待攒满 1000 条才首次训练

#### Scenario: 不足 30 条不首训

- **WHEN** 最近非预约历史少于 30 条
- **THEN** 系统 MUST NOT 产出在线模型
- **AND** MUST 返回可识别的不足/未就绪结果

#### Scenario: 首训样本混合且不去桶

- **WHEN** 最近非预约记录分属睡眠、配方奶与母乳
- **THEN** 首训 MUST 使用这些混合记录
- **AND** MUST NOT 先拆成互不可见的预测桶再分别训练

#### Scenario: 白天记录仍进入学习

- **WHEN** 最近非预约同时含白天小睡、白天喂养与夜间长睡
- **THEN** 首训与重建 MUST 仍使用这些白天记录
- **AND** MUST NOT 只把 20:00 至次日 6:00 开始的记录留给模型

#### Scenario: 19 点开始的长睡仍进入学习

- **WHEN** 一条用时记录上海时区 19:13 开始、次日清晨结束
- **THEN** 首训与重建 MUST 仍使用该条
- **AND** MUST NOT 仅因开始钟点早于 20:00 而丢掉该条

### Requirement: 时刻头 SHALL 直接学习下一次完整时刻

按宝宝学习 MUST 让时刻头直接学习该叶子下一次真实发生的完整时刻。内部标签与推理 MUST 使用相对编码，出口 `nextAt` MUST 还原为与历史 `startTime` 相同的 unix 秒，且 MUST 与该叶子 `lastStart`、预约 `nextAt` 同一量级。系统 MUST NOT 再以间隔作为时刻头标签，MUST NOT 用上次发生时刻加间隔得到 `nextAt`。推理特征 MUST 包含当前时刻，MUST 包含各用量、用时事件最近一次已完成量，MUST 能看见昨夜开始的长睡即使随后已连续记下多条白天记录。用量头与用时头 MUST 仍直接学习该次用量或用时，并 MUST 使用与时刻头相同的最近已完成用量、用时。系统 MUST NOT 再构造夜间维槽。1 小时超时 MUST NOT 进入模型。

#### Scenario: 出口是完整时刻秒

- **WHEN** 某已发生非预约叶子推理成功并给出正 `nextAt`
- **THEN** 该 `nextAt` MUST 为 unix 秒
- **AND** MUST NOT 先输出间隔再由调用方加成时刻
- **AND** MUST 与该条 `lastStart` 同为 unix 秒量级

#### Scenario: 推理看见当前时刻

- **WHEN** 同一宝宝历史未变，仅查询时刻从上午变到下午后再次推理
- **THEN** 时刻头 MUST 能使用当前时刻作为特征
- **AND** MUST NOT 在两次查询里被规定必须给出同一个尚未发生的旧点

#### Scenario: 推理看见夜间维特征

- **WHEN** 该宝宝昨夜有一次开始于 19:13 的长睡，随后白天又记下多条非预约并再次推理
- **THEN** 时刻头与用时头 MUST 能使用该次长睡的开始钟点与用时
- **AND** MUST NOT 仅因白天记录已超过 8 条就把该长睡从特征中丢掉
- **AND** MUST NOT 仅因开始钟点早于 20:00 而不让模型看见该条

#### Scenario: 推理看见跨事件最近用量用时

- **WHEN** 该宝宝最近已有配方奶用量与睡眠用时，且随后又记下多条其它非预约后再次推理
- **THEN** 时刻头、用时头与用量头 MUST 仍能使用这些最近已完成量
- **AND** MUST NOT 只让被预测的那一个叶子看见自己的量

### Requirement: Python 推理 SHALL 只返回当前之后的预测 JSON

`python-prediction` 的 infer 与 deliver 在成功时 MUST 返回根级预测 JSON，MUST 只包含仍晚于当前时刻、且为 unix 秒量级的正 `nextAt`。给不出未来时刻，或给不出 unix 秒量级时刻的根 MUST 省略。系统 MUST NOT 因该次 infer 或 deliver 写入 Pro pending、alerts、activeEtas 或展示快照，MUST NOT 由 Python PUBLISH `app:predict:pro:notify`。

#### Scenario: 过点后的原料不再带回旧点

- **WHEN** 某根上次猜点已早于当前时刻，且模型给出更晚的下一次时刻
- **THEN** Python 成功响应 MUST 含该更晚的正 `nextAt`
- **AND** MUST NOT 把已过点的旧猜当作本次原料 `nextAt`

#### Scenario: deliver 成功也不写 Pro 键

- **WHEN** Go 调用 deliver 且学习推理成功
- **THEN** 响应 MUST 含本次预测 JSON
- **AND** Python MUST NOT 改写 Pro Redis 数字键

#### Scenario: 无密钥拒绝且不写 Redis

- **WHEN** 请求 deliver 缺少有效内部密钥
- **THEN** 系统 MUST 拒绝
- **AND** MUST NOT 改写 Pro Redis 键

#### Scenario: infer 仍不写键

- **WHEN** Go 仅调用 infer 做语音问答
- **THEN** 系统 MUST 返回推理 JSON
- **AND** MUST NOT 因该次 infer 改写 Pro Redis

#### Scenario: 关推演后的只读推理不重建

- **WHEN** Go 因用户关闭某根推演通知 deliver 且 `mutation=none`
- **THEN** 系统 MUST 用当前模型推理并返回 JSON
- **AND** MUST NOT 仅因这次开关变更重建在线模型

#### Scenario: 非 unix 秒量级的 nextAt 省略

- **WHEN** 某叶子时刻头给出的正值不是与当前时刻同一量级的 unix 秒
- **THEN** 成功响应 MUST 省略依赖该叶子的根条目
- **AND** MUST NOT 用中位数、亲和或默认间隔补一个 `nextAt`

### Requirement: 机器学习时刻 SHALL 归一为 unix 秒

`python-prediction` 用于学习、推理与进行中 ETA 的历史 `startTime`/`endTime`，以及 deliver 新增载荷中的起止时刻，MUST 先归一为与历史 `startTime` 相同的 unix 秒。大于毫秒门槛的值 MUST 按毫秒折秒。归一后仍不是 unix 秒量级的时刻 MUST NOT 进入学习标签或间隔。系统 MUST NOT 把未归一的毫秒或更大数量级时刻直接当作 unix 秒去减出间隔。

#### Scenario: 毫秒时刻按秒学习

- **WHEN** ML 窗或新增载荷里某条 `startTime` 为毫秒量级，且折秒后与当前 unix 秒同量级
- **THEN** 该条 MUST 按折秒后的 unix 秒参与特征与标签
- **AND** MUST NOT 用未折秒的毫秒值计算该桶间隔

#### Scenario: 无法归一的时刻不进标签

- **WHEN** 某条起止时刻归一后仍不是 unix 秒量级
- **THEN** 该条 MUST NOT 作为时刻头或间隔样本
- **AND** MUST NOT 因此把整次推理标成已经给出合法 `nextAt`

### Requirement: 出口时间点 SHALL 与 lastStart 同为 unix 秒

推理成功给出的 `nextAt`、`lastStart`、`startAt` 与正 `expectEndAt` MUST 为与该叶子或根 `lastStart` 及预约 `nextAt` 相同格式的 unix 秒，MUST 与当前时刻同一量级。有子根的 `lastStart` MUST 为胜出子自己的最近发生时刻。`medianSec` 与正 `expectDurationSec` MUST 为秒级时长。系统 MUST NOT 返回毫秒、微秒或模型爆炸后的非秒级时间点或时长。

#### Scenario: 机器学习 nextAt 与 lastStart 同格式

- **WHEN** 某已发生非预约根推理成功并给出正 `nextAt` 与 `lastStart`
- **THEN** 该 `nextAt` 与 `lastStart` MUST 同为 unix 秒
- **AND** `nextAt` MUST NOT 比 `lastStart` 多数个数量级

#### Scenario: 进行中结束时刻也是 unix 秒

- **WHEN** 进行中用时计时给出正 `expectEndAt`
- **THEN** `startAt` 与 `expectEndAt` MUST 同为 unix 秒
- **AND** MUST NOT 把秒级 `startAt` 加上非秒级用时得到结束时刻

### Requirement: 秒级量级异常的模型 MUST 重建

盘上模型若最后学到的发生时刻或已存间隔不是 unix 秒/秒级时长量级，MUST 视为不可用于 Pro 推理。该宝宝非预约不少于 30 条时，下一次 train、infer 或 deliver MUST 按当时 ML 窗重建后再给出预测。只读 status MUST NOT 把这种模型报成已完成。重建完成前 MUST NOT 继续用该权重输出 `nextAt`。

#### Scenario: 间隔已炸的模型触发重建

- **WHEN** 盘上模型某桶已存间隔为非秒级天文数字，且该宝宝非预约不少于 30 条，随后发生 infer 或 deliver
- **THEN** 系统 MUST 按当前 ML 窗重建后再推理
- **AND** 成功响应中的 `nextAt` MUST 为 unix 秒

#### Scenario: 只读状态不把坏模型报完成

- **WHEN** 盘上模型最后发生时刻或已存间隔不是秒级量级，且只读查询 status
- **THEN** `trained` MUST 为假
- **AND** MUST NOT 因此在只读查询里改写模型文件

### Requirement: 混合尺度特征下时刻头 SHALL 仍给出历史量级时刻

首训或重建后，时刻头 MUST 在现有混合特征上给出可还原为 unix 秒的未来 `nextAt`。特征中同时存在接近 0 到 1 的钟点维、按小时计的间隔与已过时长，以及偶发跨很多天的间隔时，系统 MUST NOT 把时刻头训成非 unix 秒量级，MUST NOT 因此对全部已发生非预约根一律省略。给不出合法未来时刻的根 MUST 省略，MUST NOT 用中位数、亲和、默认间隔或截断爆炸值补时刻。

#### Scenario: 含跨天长间隔的窗重建后仍给出 unix 秒时刻

- **WHEN** 该宝宝 ML 窗内时刻已是 unix 秒，且至少一叶相邻发生间隔达到数十天，随后完成当前版本首训或重建并推理成功
- **THEN** 成功响应 MUST 含至少一个已发生非预约根的正 `nextAt`
- **AND** 这些 `nextAt` MUST 为与该根 `lastStart` 同一量级的 unix 秒
- **AND** MUST NOT 对全部已发生非预约根一律省略

#### Scenario: 爆炸偏移不得补点

- **WHEN** 某叶子时刻头给出的值无法还原为晚于当前时刻的 unix 秒
- **THEN** 系统 MUST 省略依赖该叶子的根条目
- **AND** MUST NOT 用中位数、亲和、默认间隔或截断后的数字写入该根 `nextAt`

### Requirement: version 7 在线模型 MUST 作废并按近窗重建

特征维变化后，盘上 version 7 及更早的模型文件 MUST NOT 再当作可推理的当前在线模型。该宝宝非预约合计不少于 30 条时，下一次 train、infer 或 deliver MUST 按当时最近最多 1000 条非预约重建当前版本模型后再给出预测。重建完成前 MUST NOT 继续用旧权重输出 `nextAt` 或 expect。只读 status MUST NOT 把 version 7 文件报成已完成。

#### Scenario: 部署后 version 7 触发重建

- **WHEN** 盘上仍是 version 7 在线模型，且该宝宝非预约不少于 30 条，随后发生 train、infer 或 deliver
- **THEN** 系统 MUST 重建当前版本在线模型
- **AND** 成功响应中的 `nextAt` MUST 来自重建后的模型

#### Scenario: version 7 只读状态未完成

- **WHEN** 盘上仍是 version 7 在线模型且只读查询 status
- **THEN** `trained` MUST 为假
- **AND** 当下原因 MUST 能识别为旧模型
- **AND** MUST NOT 因此改写或删除该文件

### Requirement: version 6 在线模型 MUST 作废并按近窗重建

估计器行为变更后，盘上 version 6 及更早的模型文件 MUST NOT 再当作可推理的当前在线模型。该宝宝非预约合计不少于 30 条时，下一次 train、infer 或 deliver MUST 按当时最近最多 1000 条非预约重建当前版本模型后再给出预测。重建完成前 MUST NOT 继续用旧权重输出 `nextAt` 或 expect。只读 status MUST NOT 把 version 6 文件报成已完成。

#### Scenario: 部署后 version 6 触发重建

- **WHEN** 盘上仍是 version 6 在线模型，且该宝宝非预约不少于 30 条，随后发生 train、infer 或 deliver
- **THEN** 系统 MUST 重建当前版本在线模型
- **AND** 成功响应中的 `nextAt` MUST 来自重建后的模型
- **AND** 这些 `nextAt` MUST 为 unix 秒

#### Scenario: version 6 只读状态未完成

- **WHEN** 盘上仍是 version 6 在线模型且只读查询 status
- **THEN** `trained` MUST 为假
- **AND** 当下原因 MUST 能识别为旧模型
- **AND** MUST NOT 因此改写或删除该文件

### Requirement: 非 unix 秒 nextAt MUST NOT 进入 1 小时留旧

Go 写回时，旧猜或 Python 给出的 `nextAt` 若不是与当前时刻同一量级的 unix 秒，MUST 视为无效。无效旧猜 MUST 立即作废，MUST NOT 套 1 小时留旧，MUST NOT 写入 `missedTips`。无效新值 MUST 视为该桶未给出。系统 MUST NOT 把无效 `nextAt` 写入 pending、展示或叫醒。

#### Scenario: 非 unix 秒旧猜立即作废

- **WHEN** 某桶上一份展示 `nextAt` 不是与当前时刻同一量级的 unix 秒，且该桶尚未记下新发生
- **THEN** 写回 MUST NOT 因 1 小时宽限继续保留该旧 `nextAt`
- **AND** 若 Python 给出 unix 秒量级的未来 `nextAt`，写回 MUST 改用该新值
- **AND** 该非 unix 秒旧猜 MUST NOT 进入 `missedTips`

#### Scenario: 非 unix 秒新值不得写回

- **WHEN** Python 某桶返回的正 `nextAt` 不是与当前时刻同一量级的 unix 秒
- **THEN** Go MUST 视为该桶本次未给出未来时刻
- **AND** MUST NOT 把该值写入 pending、展示或叫醒

### Requirement: Go SHALL 按 1 小时裁定 nextAt 并写回 Pro 键

Go MUST 作为 Pro pending、alerts、activeEtas 与展示快照的唯一写者。写回前 MUST 读取上一份展示，并按根裁定 `nextAt`：旧猜仍未超过 1 小时则留旧；`now - 旧 nextAt > 3600` 且 Python 给出未来时刻则用新；超过 1 小时且 Python 未给出该根则省略。无旧猜而 Python 给出未来时刻 MUST 直接用新。该根自上次写回后已有新的真实发生时，MUST 立即作废旧猜。预约 MUST NOT 套该滚动。`activeEtas.expectEndAt` MUST NOT 套该 1 小时规则。裁定换用新 `nextAt` 时 MUST 把被替换的旧猜记入该根漏记点，最多保留最近 3 个。关闭推演根 MUST NOT 仅因开关从展示快照去掉。写回成功后 MUST PUBLISH `app:predict:pro:notify`。有子根写回时 MUST 保留 Python 给出的 `leafEventId` 与该子 expect。

#### Scenario: 未满 1 小时留旧猜

- **WHEN** 某根旧 `nextAt` 已过点但尚未超过 1 小时，且该根尚未记下新发生
- **THEN** 写回后的展示与 pending MUST 仍为该旧 `nextAt`
- **AND** MUST NOT 仅因 Python 已给出更晚时刻而提前换猜

#### Scenario: 超过 1 小时改用新猜

- **WHEN** 某根旧 `nextAt` 已超过 1 小时仍未记下，且 Python 给出未来正 `nextAt`
- **THEN** 写回 MUST 使用 Python 的新 `nextAt`
- **AND** 展示 MUST 带上被替换的旧猜作为漏记点

#### Scenario: 真记下后立刻作废旧猜

- **WHEN** 该根在旧猜之后新增了一条真实发生并完成写回
- **THEN** MUST NOT 再因 1 小时宽限保留旧 `nextAt`
- **AND** 该根漏记点 MUST 清空

#### Scenario: 关闭根仍进入展示裁定

- **WHEN** 某根推演已关闭，且该根仍有未来正 `nextAt`
- **THEN** 写回后的展示 `events` MUST 仍可含该根正 `nextAt`
- **AND** MUST NOT 仅因该根关闭而跳过该根的 1 小时裁定

### Requirement: 刷新 Pro 快照 SHALL 先回旧展示再异步写回

`GET` Pro 快照时，Go MUST 先返回当前 Redis 展示。随后 MUST 异步向 Python 取当前预测，按 1 小时规则裁定并写回，再经 SSE 通知前端。没人打开 App 且无 CUD、关推演、ensure 或切轨时，系统 MUST NOT 仅因满 1 小时主动重算。

#### Scenario: 刷新先看到旧缓存

- **WHEN** 已选用 Pro 的客户端请求快照且 Redis 仍有上一份展示
- **THEN** 该次 GET MUST 先返回这份旧展示
- **AND** MUST NOT 等待本次 Python 推理完成才返回

#### Scenario: 无人刷新不因满小时重算

- **WHEN** 某桶旧 `nextAt` 已超过 1 小时，且没有快照刷新、CUD、关推演、ensure 或切轨
- **THEN** 系统 MUST NOT 仅因墙钟满 1 小时改写 Pro 键

### Requirement: Pro 出口 SHALL 覆盖推演开启且模型已给出正时刻的已发生桶

推理成功且模型已就绪时，对 ML 窗内已有真实发生的非预约根，若该根自身或某个已发生子能给出仍晚于当前时刻的正 `nextAt`，系统 MUST 在 Python 预测 JSON 中给出该根，MUST NOT 因所属根卡推演关闭而省略。有子的根 MUST 只给出一条，对应最近要发生的胜出子。系统 MUST NOT 因样本少于亲和门槛而省略已算出的正 `nextAt`。模型给不出未来时刻时 MUST 省略该根，MUST NOT 用间隔中位数、亲和算法或默认间隔补时刻。窗内该根及其子均从未发生时 MUST NOT 编造 `nextAt`。

#### Scenario: 开启且已发生的桶进入 Pro 结果

- **WHEN** 某非预约根或其子在 ML 窗内已有真实发生，所属根卡推演开启，且模型给出未来正 `nextAt`
- **THEN** 推理成功后的 JSON `events` MUST 含该根正 `nextAt`
- **AND** MUST NOT 仅因发生次数少于基础轨亲和门槛而省略

#### Scenario: 非合并子桶分别覆盖

- **WHEN** 营养品根下 AD 与 3D 均在窗内发生过且模型均给出未来正 `nextAt`，AD 的 `nextAt` 更早，该根推演开启
- **THEN** JSON `events` MUST 只含该营养品根一条
- **AND** 该条 `nextAt` MUST 等于 AD 自己给出的预测时刻
- **AND** MUST NOT 同时列出 AD 与 3D 两条根级结果

#### Scenario: 模型给不出正间隔则省略不补

- **WHEN** 某已发生根及其子的时刻头均不可用或给不出晚于当前时刻的 `nextAt`
- **THEN** 系统 MUST 省略该根
- **AND** MUST NOT 用中位数、亲和或默认间隔写入该根 `nextAt`

#### Scenario: 关闭根仍进入 Python JSON

- **WHEN** 某非预约根或其子在 ML 窗内已有真实发生，所属根卡推演已关闭，且模型给出未来正 `nextAt`
- **THEN** 推理成功后的 JSON `events` MUST 仍含该根正 `nextAt`
- **AND** MUST NOT 仅因关闭集合读取失败而省略该根或让本次推理失败

### Requirement: 关闭推演的根 SHALL 从 Pro 待办展示与预警拿掉

系统 MUST 按宝宝读取已存的关闭推演根 `eventId` 集合。Go 成功写 Pro 推送待办时，MUST 从 pending 中去掉这些根。关闭的预约根 MUST NOT 再被合并进 Pro pending。展示快照 `events` 与 `alerts` MUST 保留这些根已算出的结果。学习与推理样本 MUST 仍包含这些根的非预约历史。关闭集合缺失、为空、无法解析或读取失败时 MUST 视为全部根推演开启。进行中 `activeEtas` MUST NOT 仅因关推演而删除。

#### Scenario: 关闭非合并根拿掉全部子桶

- **WHEN** 用户关闭营养品根推演且该根本可给出正 `nextAt`
- **THEN** 随后成功写入的 Pro pending MUST NOT 含该营养品根
- **AND** 展示 `events` MUST 仍可含该根的正 `nextAt`

#### Scenario: 关闭根仍参与学习

- **WHEN** 某根推演已关闭，随后该宝宝新增一条该根下的非预约记录并完成写回
- **THEN** 系统 MUST 仍用该条做重建学习
- **AND** 写回后的展示 MUST 仍可含该关闭根的裁定结果
- **AND** Pro pending MUST 仍不含该关闭根

#### Scenario: 重新打开后加回已算出的桶

- **WHEN** 用户重新打开某根推演，且展示快照已含该根的未来正 `nextAt`
- **THEN** 随后成功写回 MUST 把该根正 `nextAt` 写回 Pro pending
- **AND** 展示 MUST NOT 要求先删再算才能再次给出该根

#### Scenario: 关闭集合读失败按全部开启

- **WHEN** Go 写回时关闭集合 Redis 读取失败，且 Python 已返回可用预测 JSON
- **THEN** 系统 MUST 视为全部根推演开启并继续写回
- **AND** MUST NOT 仅因该次读取失败把展示标为失败

### Requirement: 新增记录 SHALL 逐条在线学习

已有模型后，每新增一条非预约记录，系统 MUST 先按当时 ML 窗最近最多 1000 条混合非预约重建该宝宝模型，MUST NOT 再对该条做逐条增量更新，MUST NOT 再等待新增满 30 条。重建 MUST 使用当时窗内已含该条的混合非预约历史。重建完成后 MUST 立即用重建后的模型推理并返回本次 Pro 预测。预约新增 MUST NOT 触发时刻模型学习。

#### Scenario: 新增一条立即学习并预测

- **WHEN** 已有在线模型且成功新建一条非预约记录
- **THEN** 系统 MUST 按当时窗内近 1000 条非预约重建模型
- **AND** MUST 用重建后的模型返回本次 `nextAt` 结果
- **AND** MUST NOT 仍用更新前模型作为本次最终预测

#### Scenario: 新增超过 100 条仍继续学习

- **WHEN** 首训后累计新增使见过的非预约记录超过 1000 条
- **THEN** 随后新增 MUST 仍按当时窗内最近最多 1000 条非预约重建
- **AND** MUST NOT 仅因超过 1000 条而停止该次学习

### Requirement: 新增学习后 MUST NOT 再启动后台满额重训

已有在线模型后，每新增、修改或删除非预约记录，系统 MUST 在当次请求内按近 1000 条非预约重建，并用重建后的模型完成本次推理。系统 MUST NOT 把该重建改成异步后台任务，MUST NOT 因距上次训练累计新增达到 30 条或其他固定新增次数，再另启一次后台整模重训。首训门槛「非预约合计不少于 30 条」MUST 仍只用于首次产出模型。

#### Scenario: 新增一条不启动后台重训

- **WHEN** 已有在线模型且成功新建一条非预约并完成本次重建与推理
- **THEN** 本次返回的预测 MUST 来自重建后的在线模型
- **AND** MUST NOT 再启动后台重训

#### Scenario: 累计新增满 30 条仍只增量学习

- **WHEN** 已有在线模型，且距上次首训或重建后又新增满 30 条非预约
- **THEN** 随后这次新增 MUST 仍在当次请求内重建并立即推理
- **AND** MUST NOT 另启后台整模重训

#### Scenario: 改删仍当次重建

- **WHEN** 用户修改或删除已学习的非预约记录
- **THEN** 系统 MUST 仍在当次请求内按近 1000 条非预约重建并推理
- **AND** MUST NOT 把该重建改成异步后台任务

### Requirement: 改删 SHALL 取近 100 条重建

用户手动修改或删除历史，以及补记导致既有窗口语义变化时，系统 MUST 从 ML Redis 窗读取去掉预约后按发生时刻最近最多 1000 条非预约，重建该宝宝模型，再用重建后的模型推理。重建完成前 MUST NOT 把改删前模型当作本次最终 Pro 预测。系统 MUST NOT 为该次重建翻页拉取 history `v2/list`。新增非预约 MUST 走与改删相同的当次近窗重建。

#### Scenario: 修改用量后重建

- **WHEN** 用户把一条已学习的配方奶用量从 120 改为 80
- **THEN** 系统 MUST 按窗内近 1000 条非预约重建模型
- **AND** MUST 用重建后的模型返回预测

#### Scenario: 删除记录后重建

- **WHEN** 用户删除一条已进入模型的非预约记录
- **THEN** 系统 MUST 按窗内近 1000 条非预约重建模型
- **AND** MUST NOT 继续把已删记录当作有效学习事实

#### Scenario: 新增后也按近窗重建

- **WHEN** 用户新增一条非预约配方奶
- **THEN** 系统 MUST 按窗内近 1000 条非预约重建模型
- **AND** MUST NOT 只对这一条做增量更新后返回预测

### Requirement: 学习 SHALL 使用混合历史且出口仍按今日桶

学习 MUST 让模型接触混合事件及其用量、用时，MUST NOT 以亲和钟点权重、月龄半衰期、直方图护栏、漏记追赶、夜间窗打标或 `mergePredict` 作为 Pro 预测规则。推理出口 MUST 按根给出：无子的根用该根自己的正 `nextAt`；有子的根只用胜出子自己的正 `nextAt`，并标出该子。有把握时根条目 MUST 可带该胜出叶子的 expect。模型 MUST 能在学习中使用根下叶子的用量或用时。某根无法给出未来正 `nextAt` 时 MUST 省略该根，MUST NOT 伪造时刻。`nextAt` MUST 由时刻头直接给出的完整时刻还原为 unix 秒。系统 MUST NOT 再按间隔计算 `nextAt`。系统 MUST NOT 拆成小睡与夜睡两个出口。各用量、用时事件最近已完成量 MUST 作为额外特征，MUST NOT 替代混合历史。

#### Scenario: 合并根只出根时刻

- **WHEN** 喂养根下配方奶的未来 `nextAt` 早于母乳且推理成功
- **THEN** 该根条目 MUST 含正 `nextAt`
- **AND** 该 `nextAt` MUST 等于配方奶自己给出的预测时刻
- **AND** MUST 标出配方奶为下一个子

#### Scenario: 合并学习仍可见叶子量

- **WHEN** 喂养根下存在配方奶用量与母乳时长记录并完成学习
- **THEN** 学习过程 MUST 能使用这些叶子量
- **AND** 出口 MUST 按该根一条给出

#### Scenario: 非合并可带 expect

- **WHEN** 配方奶作为某根胜出子推理成功且用量有把握
- **THEN** 该根条目 MUST 含正 `nextAt`、`expectKind=amount` 与正 `expectAmount`

#### Scenario: 不足六十秒的正间隔不得改写成一分钟

- **WHEN** 模型直接给出的 `nextAt` 距当前时刻不足 60 秒但仍晚于当前时刻
- **THEN** 系统 MUST 按该时刻输出，或在无法给出可用未来时刻时省略该根
- **AND** MUST NOT 把该时刻改写成当前之后整 60 秒

#### Scenario: 睡眠出口仍是同一桶

- **WHEN** 同一睡眠根在白天小睡后与傍晚分别推理成功
- **THEN** 两次 MUST 仍按该睡眠根给出正 `nextAt`
- **AND** MUST NOT 改成分别输出小睡根与夜睡根

#### Scenario: 合并根推理仍看见叶子最近量

- **WHEN** 喂养根下叶子已有最近配方奶用量或母乳用时，且推理成功
- **THEN** 这些叶子的时刻推理特征 MUST 仍含这些最近已完成量
- **AND** 出口 MUST 只给该根一条结果

### Requirement: 推理特征 SHALL 钉住各用量用时事件最近已完成量

按宝宝学习与推理的当次特征 MUST 钉住各用量、用时事件最近一次已完成的量。用量事件 MUST 钉最近一次正用量，用时事件 MUST 钉最近一次正用时。进行中且尚无结束的用时 MUST NOT 当作已完成用时。缺项 MUST 填 0。这些钉扎量 MUST 对所有预测叶子可见。系统 MUST NOT 按事件是否为睡眠另开一套钉扎规则，MUST NOT 按 20:00 至次日 6:00 决定钉不钉。权重 MUST 由估计器学习。系统 MUST NOT 人工规定下次时刻必须后移，MUST NOT 在推理时放大这些钉扎量。

#### Scenario: 回看被挤出后仍看见白天用量用时

- **WHEN** 该宝宝刚记下配方奶用量与白天睡眠用时，随后又连续记下不少于 8 条其它非预约，并再次推理
- **THEN** 当次特征 MUST 仍含该次配方奶用量与该次白天睡眠用时
- **AND** MUST NOT 仅因这些记录已离开最近 8 条就把它们从当次特征丢掉

#### Scenario: 睡眠特征能看见配方奶用量

- **WHEN** 该宝宝最近有一次已完成的配方奶用量，随后推理睡眠
- **THEN** 该次睡眠推理特征 MUST 含这次配方奶用量
- **AND** MUST NOT 只把用量留给配方奶自己的推理

#### Scenario: 配方奶特征能看见睡眠用时

- **WHEN** 该宝宝最近有一次已结束的睡眠用时，随后推理配方奶
- **THEN** 该次配方奶推理特征 MUST 含这次睡眠用时
- **AND** MUST NOT 按是否睡眠决定要不要钉住该用时

#### Scenario: 进行中用时不冒充已完成

- **WHEN** 一条用时记录已开始但尚无结束时刻，并再次推理
- **THEN** 该条 MUST NOT 作为已完成用时写入对应钉扎槽
- **AND** 该记录结束并写回后，当次特征 MUST 能改用这次正用时

#### Scenario: 不规定长觉或吃多必须后移

- **WHEN** 最近一次睡眠用时长于以往，或最近一次配方奶用量大于以往，且模型已就绪并推理成功
- **THEN** 系统 MUST 仍只按时刻头给出的未来 `nextAt` 出口
- **AND** MUST NOT 仅因这次用时或用量更大就把 `nextAt` 人工改晚

### Requirement: 在线学习 SHALL 使用可逐条更新的稳定估计器

按宝宝学习 MUST 使用能根据混合历史自学昼夜与时量的树模型。首训与 CUD 重建 MUST 仍走该估计器。系统 MUST NOT 再要求逐条 `partial_fit`，MUST NOT 继续用无法自学昼夜的线性头给出 Pro 预测。该估计器 MUST 在现有混合特征上保持稳定：出现按小时计的间隔、已过时长或偶发跨很多天的间隔时，首训或重建后仍 MUST 学到与该宝宝历史同一量级的时刻、用时与用量。

#### Scenario: 首训后即可按新估计器推理

- **WHEN** 宝宝非预约不少于 30 条且完成首训
- **THEN** 随后推理 MUST 使用该树模型估计器
- **AND** MUST 仍按根返回正 `nextAt`

#### Scenario: 偶发长间隔后仍按稳定估计器出数

- **WHEN** 该宝宝混合窗含偶发跨很多天的间隔，且已完成当前版本首训或重建
- **THEN** 随后推理 MUST 仍使用该树模型估计器
- **AND** MUST 对仍能给出未来时刻的已发生根返回正 `nextAt`

### Requirement: nextAt SHALL 与该桶已观察间隔同一量级

首训或重建后，若该叶子历史相邻发生间隔明显长于 1 分钟，推理给出的 `nextAt` MUST 与该叶子已观察节律同一量级。根条目的 `nextAt` MUST 沿用其胜出叶子的该时刻。系统 MUST NOT 在多个根上一律给出当前时刻之后整 60 秒。系统 MUST NOT 因时刻头爆炸而对多个已发生根一律省略，也 MUST NOT 给出比 `lastStart` 多数个数量级的 `nextAt`。

#### Scenario: 常规喂养间隔不再是加一分钟

- **WHEN** 该宝宝睡眠或喂养间隔多为数小时，且在线模型已完成首训或重建并推理成功
- **THEN** 对应根的 `nextAt` MUST 明显晚于当前时刻之后 60 秒
- **AND** MUST NOT 对多个根一律给出当前时刻之后整一分钟

#### Scenario: 重建后喂养睡眠桶重新出现

- **WHEN** 该宝宝喂养或睡眠间隔多为数小时，当前版本模型已按秒级 ML 窗重建并推理成功
- **THEN** 对应已发生根 MUST 给出与该节律同一量级的 unix 秒 `nextAt`
- **AND** MUST NOT 只留下预约项而没有任何机器学习根

### Requirement: 非合并 expect SHALL 与已观察用时用量同一量级

用时、用量在有把握时 MUST 与该宝宝已观察用时、用量同一量级。根条目若带 expect，MUST 使用其胜出叶子的 expect。已观察睡眠用时多为数十分钟到数小时时，MUST NOT 给出个位数秒。已观察配方奶用量多为数十到数百时，MUST NOT 给出个位数用量。

#### Scenario: 睡眠用时不再是个位数秒

- **WHEN** 睡眠已有多条已结束记录，用时多为数十分钟到数小时，且推理成功并带 duration expect
- **THEN** `expectDurationSec` MUST 与这些已观察用时同一量级
- **AND** MUST NOT 给出个位数秒

#### Scenario: 配方奶用量不再是个位数

- **WHEN** 配方奶已有多条用量记录，用量多为数十到数百，且作为胜出子推理成功并带 amount expect
- **THEN** `expectAmount` MUST 与这些已观察用量同一量级
- **AND** MUST NOT 给出个位数用量

### Requirement: 旧版 MLP 在线模型 MUST 作废并按近窗重建

盘上 version 4 及更早的模型文件 MUST NOT 再当作可推理的当前在线模型。该宝宝非预约合计不少于 30 条时，下一次 train、infer 或 deliver MUST 按当时最近最多 1000 条非预约重建当前版本模型后再给出预测。重建完成前 MUST NOT 继续用旧权重输出 `nextAt` 或 expect。

#### Scenario: 部署后旧模型触发重建

- **WHEN** 盘上仍是 version 4 间隔头模型，且该宝宝非预约不少于 30 条，随后发生 train、infer 或 deliver
- **THEN** 系统 MUST 重建当前版本在线模型
- **AND** 成功响应中的 `nextAt` MUST 来自重建后的模型

#### Scenario: 旧模型只读状态未完成

- **WHEN** 盘上仍是 version 4 间隔头模型且只读查询 status
- **THEN** `trained` MUST 为假
- **AND** MUST NOT 把该文件报成当前可用在线模型

### Requirement: Pro 未就绪 MUST NOT 亲和冒充

无模型、首训不足或推理失败时，系统 MUST 返回未就绪或空事件列表，MUST NOT 调用亲和算法、Flutter 本地预测或基础轨 Redis 填补 Pro `nextAt`。

#### Scenario: 无模型不回落亲和

- **WHEN** 该宝宝尚无在线模型
- **THEN** 推理 MUST 返回未就绪
- **AND** MUST NOT 输出亲和算出的 Pro `nextAt`

### Requirement: 推理响应 SHALL 含 expect 与进行中 ETA

推理成功时，胜出叶子有把握的根条目 MUST 带与基础待办对齐的 expect 字段。对进行中用时，响应 MUST 含 `activeEtas` 项（`rootEventId`、`leafEventId`、`startAt`，有把握时正 `expectEndAt`）。单根输出 MUST 只取决于该宝宝在线模型与当前有效历史，MUST NOT 因单叶样本少而改走亲和回落。用时、用量 expect MUST 与该宝宝已观察用时、用量同一量级，MUST NOT 用个位数秒或个位数用量充数。进行中 `expectEndAt` MUST 按该用时 expect 计算。Pro MUST NOT 再因 `mergePredict` 而省略进行中的正 `expectEndAt`。

#### Scenario: 非合并推理带 expect

- **WHEN** 睡眠根推理成功且用时有把握
- **THEN** 该条 MUST 含 `eventId`、正 `nextAt`、`expectKind=duration` 与正 `expectDurationSec`
- **AND** 当已观察睡眠用时多为数十分钟到数小时时，`expectDurationSec` MUST NOT 为个位数秒

#### Scenario: 非合并进行中给出预计结束

- **WHEN** 睡眠正在计时且该叶用时预测可用
- **THEN** `activeEtas` MUST 含该进行中项及正 `expectEndAt`
- **AND** 当已观察睡眠用时多为数十分钟到数小时时，`expectEndAt` MUST NOT 只比 `startAt` 晚个位数秒

#### Scenario: 原先合并根进行中也可给预计结束

- **WHEN** 喂养根目录标记为合并预测，母乳正在计时且该叶用时预测可用
- **THEN** `activeEtas` MUST 含该进行中项及正 `expectEndAt`

### Requirement: 推理结果含结构化节律告警

写回后的 Pro 告警 MUST 能为每个有风险的非预约事件附带结构化告警列表。每条 MUST 含 `level`、`eventId`、`code`、`message`。列表 MUST 可按重要性排序，供客户端展示最重要一条与全文。告警 `code` MUST 仅为节律偏离类，至少可出现 `long_gap` 与 `short_gap`。系统 MUST NOT 产出 `code=overdue`，MUST NOT 因当前时间已晚于 `nextAt` 而写入「已超过预计时刻」类预警。告警 MUST 按 Go 裁定后的展示 `nextAt` 计算。关闭推演根上的告警 MUST 仍可留在展示快照中。

#### Scenario: 多条告警可排序

- **WHEN** 写回判定同一宝宝有不少于两条节律告警
- **THEN** 响应 MUST 给出可比较 `level` 的结构化列表
- **AND** MUST NOT 只返回无法拆分的整段自然语言而不带 `eventId`/`code`

#### Scenario: 过期不再出 overdue 预警

- **WHEN** 某开启推演桶的裁定后 `nextAt` 已早于当前时间
- **THEN** Pro `alerts` MUST NOT 含该桶 `code=overdue`
- **AND** 若同时存在间隔明显偏离，MAY 仍给出 `long_gap` 或 `short_gap`

#### Scenario: 关闭根告警仍留在展示

- **WHEN** 某根推演已关闭，且该根按裁定后展示 `nextAt` 仍构成节律告警
- **THEN** 展示快照 `alerts` MUST 仍可含该根告警
- **AND** MUST NOT 仅因关推演而在写键前丢掉该条

### Requirement: 到期后模型文件可保留

某宝宝全部绑定 wx 均无有效 Pro 时，系统 MUST 停止为新的 Pro 读路径依赖其推理结果，但 MAY 保留该宝宝模型文件以便再次开通。再次开通且最近非预约历史仍不少于 30 条时，若盘上已是当前版本在线模型则 MUST 允许复用；若仍是旧版本模型则 MUST 按当时最近最多 1000 条非预约重建。MUST NOT 复用已作废的旧版权重继续推理。该宝宝 ML Redis 窗 MUST 在已无有效 Pro 绑定时删除，再次开通时 MUST 重新预热。

#### Scenario: 再开通可复用模型

- **WHEN** 宝宝曾训过当前版本模型，全部 Pro 到期后又有 wx 重新获得有效 Pro，且最近非预约历史不少于 30 条
- **THEN** 系统 MUST 能再次为该宝宝推理
- **AND** MUST NOT 要求用户手工上传模型文件

#### Scenario: 再开通时旧模型须重建

- **WHEN** 再次开通时盘上仍是 version 4 或更早的模型，且最近非预约历史不少于 30 条
- **THEN** 系统 MUST 按当时最近最多 1000 条非预约重建当前版本模型
- **AND** MUST NOT 直接复用旧权重给出 `nextAt`

### Requirement: 语音来源预测问答 MUST 消费请求中的 wxId

当意图请求来自语音对话且带正 `wx_id`/`wxId` 时，预测问答 MUST 把该值传给 Go 内部 imminent 与 active-eta GET，由该 wx 当前已存选用决定基础轨或 Pro 轨。系统 MUST NOT 按 `deviceNo` 反查 wx。系统 MUST NOT 仅因该 wx 持有 Pro 权益就改读 Pro 轨。请求无正 `wxId` 时 MUST 读基础轨。确认续聊 MUST 使用当次请求的 `wxId`，MUST NOT 依赖 pending 里保存的选轨身份。

#### Scenario: 语音请求带正 wxId 读该 wx 选用轨

- **WHEN** 语音来源的预测问答请求带正 `wxId`，Go 因该 wx 当前选用返回对应轨的 `nextAt`
- **THEN** 播报 MUST 使用该轨锚点
- **AND** MUST NOT 改读另一轨同一事件的时刻

#### Scenario: 语音请求无 wxId 读基础轨

- **WHEN** 语音来源的预测问答请求未带正 `wxId`
- **THEN** talk MUST 按无 `wxId` 读取基础轨
- **AND** MUST NOT 用 `deviceNo` 反查某个绑定 wx 来选轨

#### Scenario: 确认续聊使用当次 wxId

- **WHEN** 上一轮预测问答进入确认，本轮确认请求带正 `wxId`
- **THEN** 确认后的预测播报 MUST 使用本轮请求的 `wxId` 向 Go 取数

### Requirement: Predict next channel SHALL match by eventId and MAY reverse-match parentEventName

When `predict_channel=next`, the service MUST load imminent pending from Go and match the spoken event primarily by `eventId` (including catalog leaf/root resolution as today). When the spoken event is a leaf and the pending item is its root, the service MUST also match that item's `leafEventId` when present. When no `eventId` or `leafEventId` match exists, and the spoken/catalog root event has a non-empty authoritative `name`, the service MUST attempt to match pending items whose optional `parentEventName` equals that name after trim. The service MUST accept items that omit `parentEventName` (legacy). The service MUST ignore `expectLeafTitle`.

#### Scenario: Child pending matched by eventId without leafTitle

- **WHEN** pending 项为根 `eventId`、含 `leafEventId` 指向该子、含 title、可选 parentEventName、无 expectLeafTitle，且用户所指事件 id 与该 `leafEventId` 对齐
- **THEN** 服务 MUST 能按 `leafEventId` 匹配并播报，MUST NOT 因缺 leafTitle 失败

#### Scenario: Root name reverse-matches child pending via parentEventName

- **WHEN** 用户话语解析到根事件（或根权威名），pending 中已有该根 `eventId` 项
- **THEN** 服务 MUST 命中该根项并播报，MUST NOT 因同时带 `leafEventId` 而判未命中

#### Scenario: Legacy root item without parentEventName

- **WHEN** pending 项无 parentEventName（旧客户端）
- **THEN** 服务 MUST 仍按 eventId 匹配，行为与今日根级兼容

### Requirement: Predict active channel SHALL tolerate missing expectEndAt and MUST NOT use parentEventName

When `predict_channel=active`, the service MUST load active-eta from Go and match by event identity as today (leaf/root/`eventId`). The service MUST NOT use `parentEventName` on active-eta (Go does not project it). When `expectEndAt` is omitted, null, or non-positive (including `0`), the service MUST still treat a otherwise-matched item as in-progress for speak purposes and MUST NOT invent an end clock time. active 通道 MUST 容忍无结束时间且 MUST NOT 编造结束钟点；MUST NOT 读 parentEventName。

#### Scenario: Active without end

- **WHEN** active-eta 项已按事件身份命中，且有 start、无正 expectEndAt（省略/null/0）
- **THEN** 服务 MUST 可播进行中语义，MUST NOT 输出具体预计结束时刻

#### Scenario: Legacy positive end still speaks end

- **WHEN** active-eta 项已命中且含正 expectEndAt
- **THEN** 服务 MUST 按既有 clock/remain 模板播报预计结束相关语义

### Requirement: python-prediction SHALL 提供只读模型运维状态

`python-prediction` MUST 提供按 `deviceNo` 查询的内部只读状态接口，并 MUST 校验与 train/infer 相同的内部密钥。查询 MUST NOT 训练、MUST NOT 推理、MUST NOT 写入或替换模型文件，MUST NOT 创建该宝宝模型目录。`trained` 为真 MUST 表示盘上存在可加载的当前版本在线模型。version 8 及更早的文件 MUST NOT 使 `trained` 为真。

#### Scenario: 无密钥拒绝

- **WHEN** 状态查询缺少有效内部密钥
- **THEN** prediction MUST 拒绝该请求

#### Scenario: 查询不写盘

- **WHEN** 运维侧按 `deviceNo` 查询尚无模型目录的宝宝
- **THEN** 响应 MUST 表明未完成
- **AND** MUST NOT 因此创建模型文件或目录

#### Scenario: 旧 MLP 文件不算已完成

- **WHEN** 盘上只有 version 8 或更早的在线模型文件且只读查询成功
- **THEN** `trained` MUST 为假
- **AND** MUST NOT 因此改写或删除该文件

### Requirement: 只读状态 SHALL 返回门槛进度

只读状态 MUST 按当下去掉预约后的非预约条数给出门槛进度。进度 MUST 含当前条数与门槛 30。未满时当前条数 MUST 为实际见到的非预约数；已满时 MUST 至少记为 30。读取 ML 窗失败时 MUST NOT 编造条数，且 MUST 标明进度未知。预约记录 MUST NOT 计入门槛。计数 MUST NOT 为该次只读查询翻页拉取 history `v2/list`。

#### Scenario: 不足 30 条给出进度

- **WHEN** 该宝宝当前非预约历史为 18 条且查询成功
- **THEN** 进度 MUST 表明 18/30
- **AND** MUST NOT 把未知或满额冒充为 18

#### Scenario: 满 30 条可记为已满

- **WHEN** 该宝宝当前非预约不少于 30 条且计数在满额后停止
- **THEN** 进度 MUST 表明已满 30
- **AND** MUST NOT 要求必须报出全量非预约总数

#### Scenario: 拉史失败不编造条数

- **WHEN** 只读状态在读取 ML 窗时失败
- **THEN** 进度 MUST 标明未知
- **AND** MUST NOT 返回伪造的当前条数

### Requirement: 只读状态 SHALL 返回学习健康

`trained` 为真时，只读状态 MUST 返回学习健康：间隔、用时、用量三类更新次数，最后学到的历史 id 与发生时刻，以及最近成功学习时间。未完成时这些数字 MAY 为 0。健康 MUST 来自当下已发布模型与只读进度，MUST NOT 依赖另存的训练流水。

#### Scenario: 已完成给出健康数字

- **WHEN** 该宝宝已有可用在线模型且查询成功
- **THEN** 响应 MUST 含三类更新次数与最后学到的历史标识
- **AND** MUST 含最近成功学习时间

#### Scenario: 未完成不假装已学

- **WHEN** 该宝宝尚无可用在线模型
- **THEN** 学习健康 MUST NOT 表现为已经完成在线学习

### Requirement: 只读状态失败原因 SHALL 仅反映当下且给运维中文

只读状态 MUST 同时给出机器码 `reason` 与给运维看的中文说明。失败原因 MUST 只描述本次查询时的当下状态，MUST NOT 把上次 train 或 infer 的异常写入进度文件或供下次查询回放。已完成且无当下失败时，中文说明 MUST 可与失败态区分。

#### Scenario: 未满门槛报样本不足

- **WHEN** 当前非预约少于 30 条且尚无可用在线模型
- **THEN** 当下原因 MUST 表示样本不足并带进度
- **AND** MUST NOT 仅报无模型
- **AND** 中文说明 MUST 让运维看出还差多少条

#### Scenario: 已满门槛仍无模型

- **WHEN** 当前非预约已满 30 条但盘上没有可用在线模型
- **THEN** 当下原因 MUST 表示尚未产出在线模型
- **AND** 中文说明 MUST 为运维可读中文

#### Scenario: 旧模型与损坏模型可区分

- **WHEN** 盘上是 version 8 或更早的在线模型，或模型文件无法读取
- **THEN** 当下原因 MUST 能区分旧模型与无法读取
- **AND** 中文说明 MUST 分别为运维说明尚未换成当前在线模型，或模型无法读取

#### Scenario: 不回放上次推理失败

- **WHEN** 上次 train 或 infer 曾失败，但本次查询时模型与门槛均为正常已完成
- **THEN** 状态 MUST 按当下已完成返回
- **AND** MUST NOT 把上次失败文案当作本次失败原因

#### Scenario: 已完成但门槛回落仍保留完成态

- **WHEN** 盘上仍有可用在线模型，但当前非预约已少于 30 条
- **THEN** `trained` MUST 仍为真
- **AND** 进度 MUST 给出当前条数
- **AND** 中文说明 MUST 点明门槛已回落

#### Scenario: 拉史失败仍返回模型当下态

- **WHEN** 盘上模型状态可判定，但本次拉历史失败
- **THEN** 响应 MUST 仍按盘上事实给出 `trained`
- **AND** 中文说明 MUST 说明门槛进度暂时查不到

### Requirement: 训推史 SHALL 来自按宝宝 ML Redis 窗

`python-prediction` 的首训、重建、推理特征和只读门槛计数 MUST 读取该宝宝 Pro/ML 专用 Redis 窗。窗内 MUST 为去掉预约后按发生时刻最近最多 1000 条非预约。系统 MUST NOT 为这些路径翻页拉取 `GET /device/history/api/v2/list`。窗缺失或不可读时 MUST 返回可识别失败或未就绪，MUST NOT 编造样本。

#### Scenario: 首训从窗取最多 1000 条

- **WHEN** 宝宝非预约不少于 30 条、尚无在线模型，且 ML 窗已预热
- **THEN** 首训 MUST 使用窗内最近最多 1000 条非预约
- **AND** MUST NOT 再请求 history `v2/list` 凑样本

#### Scenario: 窗不可读不编造样本

- **WHEN** 训推需要历史但该宝宝 ML 窗缺失或无法解析
- **THEN** 系统 MUST 返回失败或未就绪
- **AND** MUST NOT 用空列表假装已经学过

### Requirement: prediction MUST NOT 持久化历史副本

`python-prediction` MUST NOT 把首训或 CUD 后的历史写成进程外持久副本供下次取史。重部署后 MUST 重新从 ML Redis 窗读取。模型文件仍可按宝宝落盘。

#### Scenario: 重部署后仍从窗取史

- **WHEN** prediction 进程或容器重建后再次对该宝宝训推
- **THEN** 样本 MUST 来自当时的 ML Redis 窗
- **AND** MUST NOT 依赖本机残留的历史缓存文件

### Requirement: Pro 出口 SHALL 按根给出胜出子

推理成功且模型已就绪时，Python 预测 JSON、写回后的展示与 pending MUST 按非预约根给出：每个根至多一条。无子的根 MUST 用该根自己的未来正 `nextAt`。有子的根 MUST 在已发生且能给出未来时刻的子里，取 `nextAt` 最早的胜出子；根条目的 `nextAt` MUST 等于该子自己给出的预测时刻，MUST 带 `leafEventId` 标出该子。胜出子有用量或用时把握时，根条目 MUST 带该子 expect。Pro MUST NOT 再按 `mergePredict` 决定出口形状。窗内该根及其子均从未发生，或没有子能给出未来时刻时，MUST 省略该根。

#### Scenario: 有子根给出胜出子时刻

- **WHEN** 喂养根下配方奶与母乳均已发生，且配方奶的未来 `nextAt` 早于母乳
- **THEN** JSON `events` MUST 只含该喂养根一条
- **AND** 该条 `nextAt` MUST 等于配方奶自己给出的预测时刻
- **AND** 该条 MUST 含 `leafEventId` 指向配方奶

#### Scenario: 原先合并根也可带 expect

- **WHEN** 喂养根目录标记为合并预测，胜出子为配方奶且用量有把握
- **THEN** 该根条目 MUST 含正 `nextAt`
- **AND** MUST 可含 `expectKind=amount` 与正 `expectAmount`
- **AND** MUST NOT 因 `mergePredict=true` 而剥掉 expect

#### Scenario: 无子根预测自己

- **WHEN** 睡眠根无子，窗内已有睡眠发生，且模型给出未来正 `nextAt`
- **THEN** JSON `events` MUST 含该睡眠根正 `nextAt`
- **AND** MUST NOT 要求另造一个子标识

#### Scenario: 胜出子并列时取更早

- **WHEN** 某根下两个已发生子给出同一最早未来 `nextAt`
- **THEN** 该根条目 MUST 只标出一个胜出子
- **AND** MUST 取 `leafEventId` 较小的那一个

### Requirement: version 8 在线模型 MUST 作废并按近窗重建

估计器、特征与 Pro 出口变化后，盘上 version 8 及更早的模型文件 MUST NOT 再当作可推理的当前在线模型。该宝宝非预约合计不少于 30 条时，下一次 train、infer 或 deliver MUST 按当时最近最多 1000 条非预约重建当前版本模型后再给出预测。重建完成前 MUST NOT 继续用旧权重输出 `nextAt` 或 expect。只读 status MUST NOT 把 version 8 文件报成已完成。

#### Scenario: 部署后 version 8 触发重建

- **WHEN** 盘上仍是 version 8 在线模型，且该宝宝非预约不少于 30 条，随后发生 train、infer 或 deliver
- **THEN** 系统 MUST 重建当前版本在线模型
- **AND** 成功响应中的 `nextAt` MUST 来自重建后的模型

#### Scenario: version 8 只读状态未完成

- **WHEN** 盘上仍是 version 8 在线模型且只读查询 status
- **THEN** `trained` MUST 为假
- **AND** 当下原因 MUST 能识别为旧模型
- **AND** MUST NOT 因此改写或删除该文件

