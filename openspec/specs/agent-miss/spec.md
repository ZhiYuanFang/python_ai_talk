# agent-miss

## Purpose

意图漏答收件箱、固定/自适应 miss 回复与相关对话上下文的行为规格。 Miss classification, inbox counting, and outward miss wording.

<!-- migrated-from: agent-miss-adaptive-reply, agent-miss-inbox, intent-rule-gap-all-dims, intent-rule-gap-inbox, miss-reply-fill-predict-snapshot, miss-reply-recent-dialogue -->

## Requirements

### Requirement: Miss recording MUST use canonical hard failure before soft reply

When the intent path produces a final user-facing failure that matches the existing agent-miss predicate (`infer_miss_fail_kind` or equivalent), the system MUST determine `fail_kind` and write the miss-inbox record using the canonical hard failure text (or equivalent stable failure wording) before any outward miss reply replaces the user-facing `content`. The fixed outward wording MUST NOT be the sole input to miss classification or inbox counting. Confirmation /.

#### Scenario: Fixed reply does not skip inbox

- **WHEN** 系统因无法识别事件本将返回硬失败文案且随后对外改为固定话术
- **THEN** 覆盖缺口收件箱 MUST 仍新增一条记录
- **AND** 记录中的失败回复字段 MUST 为规范硬文案（或等价稳定失败文案），不得仅存固定对外话术导致无法归类

#### Scenario: Confirm still skipped

- **WHEN** 系统仅处于确认/消歧中
- **THEN** 系统 MUST NOT 因本能力写入 miss inbox，也 MUST NOT 仅为润色而改写本路径对外文案

#### Scenario: Soft reply does not skip inbox

- **WHEN** 系统因无法识别事件本将返回硬失败文案且随后生成软回复给用户
- **THEN** 覆盖缺口收件箱 MUST 仍新增一条记录
- **AND** 记录中的失败回复字段 MUST 为规范硬文案（或等价稳定失败文案），不得仅存软回复导致无法归类



### Requirement: Soft reply MUST NOT change miss positioning or barge miss semantics

Outward miss replies（含固定话术）MUST NOT reclassify the turn as a successful non-miss completion for statistics or product positioning. Barge-in concatenate-on-miss decisions MUST continue to treat the turn as agent_miss based on the canonical failure signal (`fail_kind` and/or hard failure text), not solely on whether the outward `content` still contains legacy hard phrases.

#### Scenario: Barge still sees miss

- **WHEN** 占坑轮终局为 miss 且对外已为固定话术，缓冲中仍有插话
- **THEN** 系统 MUST 仍可按既有 miss 拼接重跑规则处理
- **AND** MUST NOT 仅因对外文案缺少「无法识别/估不准」等字样而跳过拼接


### Requirement: Fixed non-AIGC miss reply

After a miss has been classified and recorded with canonical hard failure text as required above, the system MUST set the outward user `content` to exactly `我只能回答信息记录相关问题`. The system MUST NOT call an LLM to generate or rewrite that miss outward reply. The system MUST NOT recompute predict-algorithm snapshots solely for this reply path.

#### Scenario: Miss outward is fixed phrase

- **WHEN** 意图路径判定为 miss 且已（或即将）用硬文案写入 miss inbox
- **THEN** 返回给用户的 `content` MUST 为「我只能回答信息记录相关问题」
- **AND** MUST NOT 发起 miss 软回复 LLM 调用

#### Scenario: No LLM fallback needed for miss outward

- **WHEN** 本轮为 miss 终局
- **THEN** 对外主路径 MUST 为上述固定话术，MUST NOT 再依赖「LLM 失败回退硬文案」作为对外主路径


### Requirement: 终局无法回答前落问答收件箱

当意图路径即将向用户返回终局失败类回复（至少包括无法识别对应事件、暂不支持类 other、以及实现清单中的其它终局失败；不含仍可续聊的确认/消歧中状态）时，系统 SHALL 在发出该回复之前（或同一处理步内）将一条覆盖缺口记录写入独立收件箱。记录 MUST 至少包含：用户原话、系统失败回复文案、设备或用户侧标识（如 `device_no`）、时间戳；MAY 含 `conversation_id` 与失败类别。该收件箱 MUST NOT 使用规则缺口（`rule_gaps`）或时间飞轮（`feeding_time_cues`）作为存储。

#### Scenario: 无法识别事件写入 miss inbox
- **WHEN** 系统因事件无法对齐而返回「无法识别对应的事件…」类终局文案
- **THEN** 收件箱 SHALL 新增一条含该原话与该回复的记录
- **AND** MUST NOT 将该条写入 time 飞轮集合

#### Scenario: 确认中不写 miss inbox
- **WHEN** 系统仅返回软确认或消歧问句、会话仍可续聊
- **THEN** 系统 MUST NOT 因此写入覆盖缺口收件箱

### Requirement: Hub 可查删覆盖缺口

系统 SHALL 提供管理 API（或等价）供 Hub 分页列出与删除（或标记关闭）覆盖缺口记录。列表 MUST 支持按时间新→旧查看；删除 MUST 使记录不再出现在默认列表中。

#### Scenario: 列出与删除
- **WHEN** Hub 调用列出接口
- **THEN** 返回的记录 SHALL 含原话与失败回复等约定字段
- **WHEN** Hub 删除某条记录
- **THEN** 后续默认列表 MUST NOT 再包含该条
---

### Requirement: Rule misses are recorded for every gated dimension

本地规则未命中时，系统 MUST 写入规则缺口。飞轮随后命中也 MUST 记录，且 `reason` MUST 能区分飞轮命中与调用了小模型。段原文 MUST 使用同音替换后的文本，`utterance` MUST 保留 ASR 原文。形状维 MUST NOT 单独记缺口。

#### Scenario: Flywheel hit after a rule miss is still a gap

- **WHEN** 某维本地规则未命中且飞轮命中
- **THEN** 系统 MUST 写入该维缺口且标明未调用小模型

#### Scenario: LLM path is marked

- **WHEN** 某维本地规则与飞轮都未命中并调用了小模型
- **THEN** 缺口记录 MUST 标明使用了小模型

### Requirement: Gap list returns all dimensions by default

未指定 `dimension` 时，`GET /admin/rule-gaps` MUST 返回各维度的 open 缺口，而不是只返回 `time` 与 `quantity`。每条 MUST 带 `dimension`。指定 `dimension` 时 MUST 只返回该维。

#### Scenario: Default list includes a non-time gap

- **WHEN** 存在 open 的 `predict` 缺口且请求未带 `dimension`
- **THEN** 列表结果 MUST 包含该条

### Requirement: Hub lists gaps by dimension after the Python contract

兄弟仓 Go Hub 的规则缺口页 MUST 在 Python 默认列表放开之后，按维度展示并允许筛选。MUST NOT 只渲染时间与数量两块。

#### Scenario: Operator filters one dimension

- **WHEN** 运维在 Hub 选择某一维度
- **THEN** 页面 MUST 只展示该维度的缺口
---

### Requirement: 非事件维规则缺口须落库

当且仅当 **时间** 或 **数量** 维出现「规则未覆盖且调用对应小 LLM 并得到可记录结果」时，系统 SHALL 将缺口记录持久化到 Python 侧收件箱（非向量库）。记录 MUST 至少包含：`dimension`（`time`|`quantity`）、`segment_text`、`utterance`、`reason`、`created_at`、`llm_used=true`；MAY 含 `llm_result` 摘要、`device_no`、`status`。系统 MUST NOT 因 TYPE/SHAPE/EVENT 维 LLM 或类型飞轮写入缺口。系统 MUST NOT 将 number 缺量追问（无量线索）作为 Hub 默认展示的规则缺口主来源。

#### Scenario: 时间规则 miss 且 LLM 捕捉
- **WHEN** 时间维规则半命中或抽空后调用 TIME 小 LLM
- **THEN** 系统 SHALL 写入一条 `dimension=time` 且 `llm_used=true` 的缺口记录

#### Scenario: TYPE 兜底不进缺口
- **WHEN** TYPE 小 LLM 被调用或类型关键字写入飞轮
- **THEN** 系统 SHALL NOT 写入 `dimension=type` 的规则缺口

### Requirement: 短窗去重

系统 SHALL 对相同 `dimension` + 规范化 `segment_text` 在短时间窗内去重，避免重复刷屏。

#### Scenario: 连发同一缺口
- **WHEN** 同一设备短窗内多次触发相同维度与相同段原文缺口
- **THEN** 系统 SHALL NOT 为每一次都新增独立 open 记录（更新计数或跳过均可）

### Requirement: Python admin 列表与标已处理

系统 SHALL 提供管理端 HTTP API（如 `/v1/admin/rule-gaps`）支持分页列表（默认新→旧）、按维度/状态筛选，以及将记录标为已处理（`dismissed`）或删除。**默认列表（未指定 dimension 时）MUST 仅包含 `time` 与 `quantity`。** 鉴权依赖内网调用，与意图缓存 admin 同级。

#### Scenario: 默认列表只有 TIME/QTY
- **WHEN** 管理端 GET 缺口列表且未传 dimension 过滤
- **THEN** 响应 items 的 dimension SHALL 仅能为 time 或 quantity
- **AND** SHALL NOT 包含 type、shape、event

#### Scenario: 标已处理
- **WHEN** 管理端将某条 status 更新为 dismissed
- **THEN** 后续默认 open 列表 SHALL NOT 再展示该条（除非筛选包含 dismissed）

### Requirement: 缺口不得自动改规则或写事件飞轮

缺口收件箱 MUST NOT 自动生成或热更新代码规则；MUST NOT 因缺口记录而写入事件短说法向量库。整理规则由人工改代码发版完成。

#### Scenario: 写入缺口不改向量库
- **WHEN** 一条时间维缺口被落库
- **THEN** 系统 SHALL NOT 因此向 `feeding_intents` 事件说法库新增 document

### Requirement: 形态维 LLM 兜底须标记 llm_used

当形态维因计时开/关暧昧调用 SHAPE 小 LLM 时，系统 SHALL 写入 `dimension=shape`（或等价）的缺口记录，且 MUST 含 `llm_used=true`，MAY 含 `llm_result` 摘要。

#### Scenario: SHAPE 兜底记缺口
- **WHEN** 系统对某段调用 SHAPE 小 LLM
- **THEN** 缺口收件箱 SHALL 有对应 shape 维记录且 `llm_used` 为真

### Requirement: 缺口不得写入类型或事件飞轮

缺口收件箱 MUST NOT 自动生成或热更新代码规则；MUST NOT 因缺口记录而写入事件短说法库或类型关键字库。TIME/QTY 规则整理由人工改代码发版完成；TYPE/EVENT 飞轮由运行时关键字写入与 Hub 向量页整理。

#### Scenario: 时间缺口不写类型库
- **WHEN** 一条 time 维缺口被落库
- **THEN** 系统 SHALL NOT 因此向类型关键字集合或 `feeding_intents` 新增 document

### Requirement: 规则缺口须落在 Chroma 持久目录内

系统 SHALL 将规则缺口收件箱持久化为 JSONL（或等价文件），路径 MUST 位于配置的 Chroma 持久化目录之下（如 `{CHROMA_PERSIST_DIR}/rule_gaps/gaps.jsonl`）。系统 MUST NOT 将权威缺口文件写到该持久目录的父级兄弟路径（如 `chroma_db/../rule_gaps`），以免脱离既有 Docker chroma 卷而导致容器重建丢数据。

#### Scenario: 文件在 chroma 卷内
- **WHEN** 服务写入一条规则缺口且 `CHROMA_PERSIST_DIR` 指向已挂载的 chroma 数据目录
- **THEN** 缺口文件路径 SHALL 以该目录为前缀（含子目录 `rule_gaps`）
- **AND** MUST NOT 仅依赖未挂载的容器可写层作为权威存储

### Requirement: open 缺口须稳留至人工处理

系统 MUST NOT 因进程重启、服务重启或容器重建（在 chroma 持久卷保留的前提下）删除、截断或清空 `status=open` 的规则缺口记录。系统 MUST NOT 因 `CLEAR_FEEDING_INTENTS_ON_STARTUP`（或等价意图集合清空开关）改动规则缺口文件。仅当管理端将记录标为已处理（如 `dismissed`）或显式删除时，该条方可从默认 open 列表消失。

#### Scenario: 重建容器后 open 仍在
- **WHEN** 已有 open 缺口落在 chroma 持久卷内，且运维重建容器但保留该卷
- **THEN** 管理端默认 open 列表 SHALL 仍能读到这些记录

#### Scenario: 清意图库不影响缺口
- **WHEN** 启动时 `CLEAR_FEEDING_INTENTS_ON_STARTUP=true` 清空 `feeding_intents`
- **THEN** 系统 SHALL NOT 因此删除或清空规则缺口 JSONL

### Requirement: 旧路径一次性迁移

当新路径（chroma 目录内）尚无有效缺口文件，且旧路径 `CHROMA_PERSIST_DIR/../rule_gaps/gaps.jsonl`（或等价兄弟路径）存在可读内容时，系统 SHALL 在初始化缺口存储时将该文件一次性迁移到新路径。迁移失败 MUST NOT 阻断服务启动；MUST 记录日志。若新路径已有内容，系统 MUST NOT 用旧文件覆盖新文件。

#### Scenario: 升级迁入旧箱
- **WHEN** 旧路径存在非空 `gaps.jsonl` 且新路径不存在或为空
- **THEN** 系统 SHALL 将内容迁至新路径，使后续列表可读到原记录

### Requirement: 时间维规则缺口与飞轮并存

当时间维规则未覆盖并调用 TIME 小 LLM 时，系统 SHALL 写入规则缺口（`dimension=time`，`llm_used=true` 等既有字段约定）。时间相对配方飞轮 MAY 作为热路径加速；系统 MUST NOT 因存在时间飞轮而取消时间缺口机制。数量飞轮 MUST NOT 取消时间缺口机制。

#### Scenario: TIME LLM 仍进缺口箱
- **WHEN** 时间规则与时间飞轮均未满足后调用 TIME LLM
- **THEN** 规则缺口收件箱 SHALL 有对应 time 维记录
---

### Requirement: 兜底无快照时先生成

当覆盖缺口的对外回答需要预测快照，且该设备没有快照（键不存在，或 `by_root` 为空）时，系统 MUST 先按问预测使用的近 7 日间隔算法，为字典中每个根生成结果，并把 `status=ok` 的根写入预测快照，再使用这份快照组织同一次回答。已有非空快照时，系统 MUST 直接使用，MUST NOT 重算。

#### Scenario: 落库删掉快照后的兜底

- **WHEN** 喂养记录落库成功已删除该设备预测快照，随后进入兜底回答
- **THEN** 系统先生成并写入快照，再把该快照交给回答模型

#### Scenario: 已有快照不重算

- **WHEN** 兜底回答时 Redis 中已有非空 `by_root`
- **THEN** 系统使用已有快照，且不拉取近 7 日历史

### Requirement: 生成失败不阻断兜底

生成过程拿不到事件字典、拉史失败或没有任何 `status=ok` 的根时，系统 MUST 仍完成兜底回答，并按无快照组织提示。系统 MUST NOT 因此改走硬文案，除非回答模型本身失败。

#### Scenario: 没有可写入的根

- **WHEN** 快照缺失且间隔算法没有任何成功根
- **THEN** 兜底提示中说明没有预测快照，并继续调用回答模型

### Requirement: 增删改仍删除快照

喂养记录在本服务落库成功后，系统 MUST 继续删除该设备的整份预测快照。系统 MUST NOT 在这次落库时重算或写回快照。快照 TTL MUST 仍为 10 分钟。

#### Scenario: 记一笔成功

- **WHEN** 新增、修改或删除在本服务落库成功
- **THEN** 该设备预测快照被删除，且本次落库不写入新快照
---

### Requirement: Intent SHALL keep a ten-minute spoken dialogue window

After an intent turn produces a non-empty outward reply, the system MUST append that turn for the device: the parent utterance, the reply actually spoken, and a timestamp. Confirm prompts and persist receipts MUST be included. When the outward reply is a miss soft reply, the stored assistant text MUST be that soft reply, not the internal hard text. Empty replies MUST NOT be stored. The window MUST drop turns older than 10 minutes. This store MUST be separate from the clinic.

#### Scenario: Spoken miss reply is what gets stored

- **WHEN** 本轮对外念的是漏答自由回答
- **THEN** 记录中的回答 MUST 是该自由回答，MUST NOT 是内部硬文案

#### Scenario: Quiet device drops old turns

- **WHEN** 上一轮早于 10 分钟
- **THEN** 再次读取时 MUST NOT 再包含该轮

### Requirement: Miss soft reply SHALL inject recent dialogue within a length budget

When building the miss soft-reply prompt, the system MUST include prior turns from the ten-minute window that fit in about 800 characters, newest turns first. Older turns that do not fit MUST be omitted. A single over-long side of a turn MUST be shortened to a prefix. The current utterance MUST remain its own line and MUST NOT be duplicated as a prior turn. If no prior turn fits, the prompt MUST omit the dialogue block and MUST still include the utterance, baby profile, and.

#### Scenario: Budget drops older turns

- **WHEN** 10 分钟内的来回拼在一起超过约 800 字
- **THEN** 提示词 MUST 保留较新的轮，MUST 可以不包含更早的轮，且 MUST 仍包含当前原话与预测快照

#### Scenario: Empty window

- **WHEN** 该设备 10 分钟内没有更早的来回
- **THEN** 提示词 MUST NOT 出现近况段，回答输入仍包含原话、宝宝画像和预测快照
---
