# feeding-flywheel

## Purpose

意图缓存飞轮、事件向量、cue/词典与知识向量管理的行为规格。 Data flywheels that accelerate intent matching without tip product lines.

<!-- migrated-from: clinic-tip-event-dictionary-channel, cue-document-lookup, event-dictionary-cache-hardening, event-dictionary-state-injection, event-vector-dict-fields, event-vector-store-singleton, feeding-events-vector-store, feeding-intent-data-flywheel, feeding-intent-vector-matching, intent-cache-flywheel, intent-event-phrase-flywheel, intent-flywheel-layers, intent-history-speak-flywheel, intent-qty-remark-flywheel, intent-time-flywheel-all-rails, intent-time-relative-flywheel, intent-type-keyword-flywheel, intent-type-vector-admin-api, intent-vector-admin-api, intent-vector-admin-hub, intent-vector-search-api, knowledge-flywheel, knowledge-management-api, knowledge-quality-hard-filter, knowledge-web-ui, leaf-only-event-dictionary, per-dim-pinyin-view -->

## Requirements

### Requirement: ClinicState 声明事件字典通道

`ClinicState` SHALL 为 Pydantic 模型，并包含字段 `event_dictionary`（与意图 State 同名同义的事件字典列表），使 LangGraph 在图执行期间保留路由或嵌套调用写入的事件字典。

#### Scenario: 非空字典进入 clinic 图后仍可见
- **WHEN** 以含非空 `event_dictionary` 的初始 state 执行 `clinic_graph`（或至少执行到 `judge_data_requirement`）
- **THEN** 该节点读到的 `event_dictionary` SHALL 为非空列表
- **AND** SHALL NOT 仅因 State 未声明通道而打印「事件字典为空，使用默认数据需求」

### Requirement: TipState 声明事件字典通道

`TipState` SHALL 为 Pydantic 模型，并同样声明 `event_dictionary`，使 tip 图中依赖该字段的共享节点（含 `judge_data_requirement`）能读到路由注入值。

#### Scenario: 非空字典进入 tip 图后仍可见
- **WHEN** 以含非空 `event_dictionary` 的初始 state 执行 tip 路径至 `judge_data_requirement`
- **THEN** 该节点读到的 `event_dictionary` SHALL 为非空列表

### Requirement: 未声明通道不得再成为空字典根因

在路由已注入且缓存返回非空的前提下，clinic/tip 的「事件字典为空」告警 SHALL NOT 由 State 模型缺字段或补丁合并丢字段导致。

#### Scenario: 注入成功时不应误报空
- **WHEN** `event_cache.get_event_dictionary()` 返回非空且路由写入 initial_state
- **THEN** clinic/tip 图内 `judge_data_requirement` SHALL 看到同一非空列表（允许引用相等或深拷贝等价）
---

### Requirement: 按 document 精确查询九个飞轮

系统 MUST 提供 `GET /v1/admin/cues/by-document`。查询参数 `document` 在去除首尾空白后 MUST 与条目的 document 精确相等才算命中。系统 MUST 查询且只查询这九个集合：`feeding_op_cues`、`feeding_intents`、`feeding_qty_cues`、`feeding_time_cues`、`feeding_remark_cues`、`feeding_read_source_cues`、`feeding_predict_cues`、`feeding_history_speak_cues`、`feeding_locate_cues`。每条命中 MUST 包含维度键、集合名、向量 id、document 与 payload。系统 MUST NOT 把该接口实现为向量近邻检索。

#### Scenario: 同一原文命中多个维度

- **WHEN** 调用方传入一句已同时写入 OP 轨与备注飞轮的原文
- **THEN** 响应 MUST 包含这两条命中，且维度键分别为 `op` 与 `remark`

#### Scenario: 空白查询被拒绝

- **WHEN** `document` 去除空白后为空
- **THEN** 系统 MUST 拒绝该请求，且 MUST NOT 扫描集合

#### Scenario: 任一集合失败则整次失败

- **WHEN** 九个集合中有一个读取失败
- **THEN** 系统 MUST 让本次查询失败，且 MUST NOT 只返回其余集合的命中
---

### Requirement: 空列表不写入长 TTL 缓存

当兄弟仓返回的事件字典为空列表时，`EventCache` SHALL NOT 将其作为成功结果写入默认长 TTL 缓存（24h），以免后续请求长期命中空缓存。

#### Scenario: 空结果不毒化缓存
- **WHEN** `http_client.get_event_dictionary()` 返回 `[]`
- **THEN** 缓存中 SHALL NOT 长期保存该空列表作为命中项
- **AND** 日志 SHALL 记录空结果警告（标明未缓存或仅短时策略）

### Requirement: 拉取失败可观测

当获取事件字典因 HTTP/网络错误失败时，系统 SHALL 记录含失败原因的错误日志，且 SHALL NOT 将失败伪造成已缓存的空字典成功路径。

#### Scenario: HTTP 失败不静默变空缓存
- **WHEN** 兄弟仓请求抛出 HTTP 错误
- **THEN** 错误 SHALL 向上传播或被明确记录
- **AND** SHALL NOT 写入「成功空列表」的长 TTL 缓存项
---
---

### Requirement: Clinic 路径注入事件字典

`/v1/clinic/stream`（及非流式若存在）在构建初始 State 时 SHALL 调用 `event_cache.get_event_dictionary()`，并将结果写入 `event_dictionary` 字段后进入 `clinic_graph`。

#### Scenario: clinic 请求进入 judge 时带有字典
- **WHEN** 事件字典拉取成功且非空，客户端调用 clinic stream
- **THEN** `judge_data_requirement` SHALL 读到非空 `event_dictionary`
- **AND** SHALL NOT 仅因未注入而打印「事件字典为空，使用默认数据需求」

### Requirement: 嵌套 clinic 透传事件字典

`call_clinic_agent` 构造 `clinic_state` 时 SHALL 包含 `event_dictionary`（优先使用意图 State 已有值，否则自行从 `event_cache` 获取）。

#### Scenario: conversation/suggest 进入嵌套 clinic
- **WHEN** 意图图路由到 `call_clinic_agent` 且缓存中有非空事件字典
- **THEN** 嵌套 `clinic_graph` 的 judge 节点 SHALL 看到非空 `event_dictionary`

### Requirement: Tip 路径在需要时注入

若 tip 执行路径包含依赖事件字典的节点（如 `judge_data_requirement`），tip 路由 SHALL 同样注入 `event_dictionary`；若 tip 图不依赖该字段，可省略但不得破坏现有 tip 行为。

#### Scenario: tip 图需要字典时已注入
- **WHEN** tip 图会执行 `judge_data_requirement`
- **THEN** 初始 State SHALL 含 `event_dictionary`
---
---

### Requirement: Initialize events from normalized dictionary fields

When initializing the feeding event vector store from an event dictionary, the system SHALL read event identity and name from `event_id` / `event_name`, falling back to `id` / `name` when the preferred keys are absent.

#### Scenario: Normalized dictionary events are ingested
- **WHEN** `initialize_events` receives events shaped like `{"event_id": 52, "event_name": "站练习", ...}`
- **THEN** the system SHALL add standard vector entries for those events and SHALL NOT log them as invalid solely due to missing `id` / `name`

#### Scenario: Legacy id/name dictionary still works
- **WHEN** `initialize_events` receives events shaped like `{"id": 52, "name": "站练习"}`
- **THEN** the system SHALL still add standard vector entries for those events

#### Scenario: Truly incomplete events are skipped with a clear warning
- **WHEN** an event lacks both `event_id` and `id`, or lacks both `event_name` and `name`
- **THEN** the system SHALL skip that event and SHALL emit a warning that indicates missing identity or name fields

### Requirement: Sync events uses the same field resolution

When synchronizing added or modified events into the feeding event vector store, the system SHALL resolve event identity and name using the same `event_id`/`event_name` with `id`/`name` fallback rules as initialization.

#### Scenario: Added event with event_id is synced
- **WHEN** `sync_events` processes an added event containing `event_id` and `event_name`
- **THEN** the system SHALL write standard entries keyed by that event identity (not empty id/name)
---
---

### Requirement: Vector match node reuses module singleton

喂养意图向量匹配节点 MUST 使用模块级单例 `event_vector_store` 执行检索，MUST NOT 在每次节点调用时构造新的 `EventVectorStore` 实例。

#### Scenario: Match uses shared singleton

- **WHEN** 意图图执行 `match_event_by_vector` 且用户输入非空
- **THEN** 节点 SHALL 调用模块级 `event_vector_store.search_events`（或等价公开方法）
- **AND** SHALL NOT 执行 `EventVectorStore()` 以创建新实例

#### Scenario: Embedding and Chroma initialize once per process instance

- **WHEN** 同一进程内模块级 `event_vector_store` 已完成 `_ensure_initialized`
- **AND** 后续请求再次进入向量匹配
- **THEN** 系统 SHALL NOT 再次加载 Embedding 模型或重建 Chroma PersistentClient
- **AND** SHALL NOT 再次打印「喂养事件向量存储初始化完成」

### Requirement: Event dictionary 24-hour refresh unchanged

事件字典缓存的 24 小时（或 `event_cache_ttl_hours` 配置）刷新行为 MUST 保持不变；本变更 MUST NOT 修改 TTL、缓存命中逻辑或缓存更新时的向量同步触发条件。

#### Scenario: Cache hit within TTL

- **WHEN** 事件字典已缓存且未超过 TTL
- **AND** 业务路径请求事件字典
- **THEN** 系统 SHALL 返回缓存数据且 SHALL NOT 调用兄弟仓事件字典接口

#### Scenario: Cache miss after TTL triggers API and sync

- **WHEN** 事件字典缓存已过期（或未命中）
- **AND** 业务路径请求事件字典
- **THEN** 系统 SHALL 从兄弟仓重新获取事件字典
- **AND** SHALL 按现有逻辑调用 `_sync_vector_store_if_changed`（首次 `initialize_events`，其后差分 `sync_events`）

### Requirement: Feeding data flywheel remains effective

数据飞轮写入 MUST 继续写入与向量匹配相同的 `feeding_events` 集合；用户表达（`source=user`）MUST NOT 被标准事件同步清空。匹配与飞轮 MUST 共享同一模块级向量存储实例。

#### Scenario: Confirm after LLM match adds user expression

- **WHEN** 用户确认意图且 `match_source` 为 `llm`
- **THEN** 系统 SHALL 通过模块级 `event_vector_store.add_user_expression` 将用户表达写入向量库（`source=user`）

#### Scenario: Confirm after vector match increments success count

- **WHEN** 用户确认意图且 `match_source` 为 `vector` 且存在 `matched_vector_id`
- **THEN** 系统 SHALL 对该向量 ID 递增 `success_count`

#### Scenario: Standard sync preserves user expressions

- **WHEN** 事件字典刷新触发 `initialize_events` 或 `sync_events`
- **THEN** 系统 SHALL 仅变更 `source=standard` 的记录
- **AND** SHALL 保留已有 `source=user` 的用户表达记录
---
---

### Requirement: 拆除 feeding_events 存储与同步

系统 MUST 删除喂养事件名向量存储实现（`EventVectorStore` / `event_vector_store.py` 或等价）。服务启动、事件字典刷新与构建脚本 MUST NOT 再创建、初始化或同步 Chroma `feeding_events`。系统 MUST NOT 将事件字典标准名或动作变体写入任何仍命名为 `feeding_events` 的集合。知识库 Collection 与意图缓存 `feeding_intents` MUST NOT 因本条被删除或清空。

#### Scenario: 启动不再建 feeding_events
- **WHEN** 服务启动且事件字典可获取
- **THEN** 系统 SHALL NOT 创建或填充 `feeding_events`
- **AND** SHALL 仍可初始化知识库向量（若该路径需要）

#### Scenario: 字典变更不同步事件名向量
- **WHEN** 事件字典新增或改名叶子事件
- **THEN** 系统 SHALL 更新内存/缓存中的事件字典供分类提示使用
- **AND** SHALL NOT 向 `feeding_events` 写入标准条目或动作变体

### Requirement: 不得再提供 feeding_events 标准向量重建开关

因 `feeding_events` 已拆除，系统 MUST NOT 再实现或配置 `REBUILD_FEEDING_STANDARD_EVENTS`。运维清空意图缓存 MUST 使用 `CLEAR_FEEDING_INTENTS_ON_STARTUP`，且仅作用于 `feeding_intents`。

#### Scenario: Startup does not rebuild feeding_events standard rows
- **WHEN** 服务启动
- **THEN** 系统 SHALL NOT 读取或执行 `REBUILD_FEEDING_STANDARD_EVENTS`
- **AND** SHALL NOT 因任何启动开关重建 `feeding_events` 的 source=standard 条目
---

### Requirement: 停止单事件用户表达飞轮

系统 MUST 删除单事件用户表达飞轮相关代码（含 `add_user_expression`、用户表达的匹配/成功计数递增、针对用户表达的清理，以及确认路径上的飞轮写入）。系统 MUST NOT 再将用户原话作为 `feeding_events` 中 `source=user` 的单事件表达写入。`feeding_events` 整库随 `feeding-events-vector-store` 拆除，存量用户表达不再参与任何意图检索。知识库 `source=user` MUST NOT 随本条删除。

#### Scenario: 确认后不写 user 表达
- **WHEN** 用户确认喂养意图正确并落库成功
- **THEN** 系统 SHALL NOT 调用 `add_user_expression`（该 API 应已删除或无引用）
- **AND** SHALL 按意图缓存能力写入整份意图（若该次允许缓存）
---

### Requirement: 意图路径不得做事件名向量匹配

意图分析图 MUST NOT 注册或调用 `match_event_by_vector`。系统 MUST NOT 再用 `feeding_events`（或等价事件名向量库）对用户输入做 Top-1 事件名相似度匹配，并据此直接定为 feeding create、跳过分类或免确认。冷启动未见过的句子 SHALL 进入分类 LLM（可先做备注探针）。知识库向量检索 MUST NOT 随本条删除。

#### Scenario: 首次记事件走分类
- **WHEN** 用户输入「开始睡眠」且意图缓存未命中
- **THEN** 系统 SHALL 进入 `classify_intent`（或确认 pending）
- **AND** SHALL NOT 因标准事件名向量高分直接 END 并落库

#### Scenario: 复合句不会被事件名短路
- **WHEN** 用户输入「吃完奶，换了尿布」且意图缓存未命中
- **THEN** 系统 SHALL 进入分类以保留多事件可能
- **AND** SHALL NOT 存在事件名向量节点将其压成单事件 create

#### Scenario: 查询句不会被事件名落 feeding
- **WHEN** 用户输入「上一次拉屎是什么时候」
- **THEN** 系统 SHALL 经分类或缓存得到 `op=read`（或等价查记录）
- **AND** SHALL NOT 经事件名向量定为 feeding create

### Requirement: 禁止整句整包意图向量回放

系统 MUST NOT 使用「用户整句 embedding 近邻 → 回放缓存的完整多事件意图并免确认执行」作为喂养意图匹配主策略。向量匹配若存在，MUST 仅用于段级 **事件身份**（短说法库），MUST NOT 单独决定 quantity/time/op 整包。

#### Scenario: 复合句不因近邻整包落库
- **WHEN** 用户输入「换尿布了，洗澡了，吃了120奶，睡觉了」
- **AND** 库中存在短说法或历史文档与「换尿布…拉臭臭」相近
- **THEN** 系统 SHALL NOT 仅据此免确认写入单条拉屎（或单条换尿布叶子）并忽略其它并列事件
---

### Requirement: 已确认原话缓存为整份 CRUD 意图

系统 SHALL 在用户确认（或意图缓存高置信命中后直接执行）且批量落库至少一条成功后，将 **改写后的独立问答句**（不得是「嗯/是的」等续聊词）写入独立意图缓存（不得作为已拆除的 `feeding_events` 单事件表达）。缓存载荷 MUST 包含操作 `op`（`create|read|update|delete`）及 `events` 列表（可多件）；查记录可含 `remark_keyword`。系统 MUST NOT 将具体历史记录主键 `history_id` 作为改/删缓存的可复用字段写入。未确认或零条成功 MUST NOT 写缓存。

#### Scenario: 多事件确认后整句可再次命中
- **WHEN** 用户输入「吃完奶，换了尿布」并确认 `create` 且 `events` 含喝奶与换尿布两件叶子
- **AND** 落库成功
- **THEN** 系统 SHALL 将改写后的独立句与整份 `{op: create, events: [...]}` 写入意图缓存
- **AND** SHALL NOT 把该整句仅关联到其中一个 `event_id`
- **AND** SHALL NOT 缓存本轮 `history_id`

#### Scenario: 改删缓存不含记录主键
- **WHEN** 用户确认「把刚才喝奶改成 150」且执行成功
- **THEN** 写入缓存的载荷 MUST NOT 依赖本轮解析出的 `history_id` 作为下次直接执行目标
- **AND** 下次命中后系统 MUST 重新查询最近记录再执行

### Requirement: 意图缓存是意图路径唯一向量匹配

当意图缓存 **相似度** 达到实现所定高置信阈值 **且** 该条 **质量分** 达到实现所定下限时，系统 SHALL 采用缓存中的 `op` 与 `events` 作为意图结果。系统 MUST NOT 再查询 `feeding_events` 或任何事件名向量以覆盖该结果。相似度不足、质量分不足、或短窗内对刚免确认执行过的同一问再问，SHALL 进入未命中路径（可先备注探针再分类），SHALL NOT 降级到事件名 Top-1。

#### Scenario: 缓存命中跳过分类
- **WHEN** 用户再次输入与已缓存多事件原话高度相似的句子
- **AND** 该条质量分不低于下限
- **AND** 并非同一设备短窗内对刚免确认执行过的同一问
- **THEN** 系统 SHALL 复述缓存的多事件 `create` 结果进入执行层
- **AND** SHALL NOT 再检索事件名向量

#### Scenario: 质量分不足当未命中
- **WHEN** 最相似缓存条相似度达到高置信阈值
- **AND** 其质量分低于下限
- **THEN** 系统 SHALL 视为未命中
- **AND** SHALL 进入分类（可先备注探针）
- **AND** SHALL NOT 免确认执行该条载荷

### Requirement: 改删命中后必须现查再执行

意图缓存命中 `op` 为 `update` 或 `delete` 时，系统 MUST 先按事件向兄弟仓查询当前应操作的历史行，再调用更新或删除接口。查询失败或找不到行时 MUST NOT 写库，MUST 在 `content` 中说明。

#### Scenario: 删除命中但无记录
- **WHEN** 缓存命中 `delete` 某事件
- **AND** latest/filter 返回空
- **THEN** 系统 SHALL NOT 调用删除 HTTP
- **AND** `content` SHALL 说明未找到可删记录

### Requirement: 查记录缓存带备注关键词不带事件假名

当查记录因备注探针确认并成功播报后写入缓存时，载荷 MUST 使用字典 `event_ids` 与 `remark_keyword`，MUST NOT 把用户口中的专名（如 AD）写成 `event_id` 或新事件名。

#### Scenario: AD 查询缓存营养品
- **WHEN** 用户确认「查询上一次营养品（备注 AD）」且模板播报成功
- **THEN** 写入缓存的 SHALL 为 `op=read`、营养品 `event_id`、`remark_keyword=AD`
- **AND** MUST NOT 缓存事件名为 AD

### Requirement: 意图缓存条目带质量分

`feeding_intents` 每条 MUST 在顶层 metadata 保存 `quality_score`（不得只放在 payload JSON 内）。新写入默认 0.8。检索命中判定 MUST 同时检查相似度与质量分（质量下限 0.7，缺省元数据按 0.8）。同一 document 已存在时 MUST 更新该条而非另写 uuid 分身。

#### Scenario: New cache row has quality
- **WHEN** 用户确认查记录或落库成功并写入意图缓存
- **THEN** 该条 metadata SHALL 含 `quality_score`
- **AND** 初始值 SHALL 为 0.8

### Requirement: 短窗重复同一问扣分并当未命中

系统 SHALL 按设备记住最近一次 **意图缓存免确认执行** 的问句与向量 id（滑动短窗，默认 3 分钟）。当同一 `device_no` 在窗内再次提交同一问（规范化后相等）且将命中该缓存时，系统 MUST 将该条 `quality_score` 减少 0.2（不低于 0），MUST 视为未命中并走分类确认，MUST NOT 再次免确认执行。窗口外再说同一句 MAY 正常命中。未确认路径 MUST NOT 因本条写入新缓存。

#### Scenario: Immediate repeat after cache skip-confirm
- **WHEN** 缓存高置信命中并已免确认执行
- **AND** 同一设备在短窗内再次输入同一问
- **THEN** 系统 SHALL 降低该缓存条质量分
- **AND** SHALL 进入未命中逻辑（分类且需确认，除非随后再次命中其他达标条）
- **AND** SHALL NOT 本轮再次免确认执行原载荷

#### Scenario: Next day same question still hits
- **WHEN** 用户隔日再说已缓存且质量分仍达标的同一问
- **AND** 短窗已过期
- **THEN** 系统 MAY 免确认采用缓存

### Requirement: 查父缓存存父 id 不存展开叶子列表

当查记录因父事件确认并成功播报后写入缓存时，载荷 MUST 使用父事件的 `event_id` / `event_name` / `event_ids`（父 id），MUST NOT 把展开后的子孙叶子 id 列表当作可复用查询目标。下次命中后系统 MUST 再展开叶子拉史。

#### Scenario: Diaper query cache keeps parent id
- **WHEN** 用户确认查询换尿布并模板播报成功
- **THEN** 写入缓存的 SHALL 为 `op=read` 与父事件换尿布的 id
- **AND** MUST NOT 仅缓存尿尿与拉屎两个叶子 id 作为下次直接分别点查目标

### Requirement: 定时清理低质量意图缓存

系统 SHALL 定期删除 `feeding_intents` 中 `quality_score` 低于 0.3 的条目。清理 MUST NOT 删除或清空 `mother_baby_knowledge` 或其他非意图缓存 Collection。

#### Scenario: Low score intent row removed
- **WHEN** 定期清理任务运行
- **AND** 某 `feeding_intents` 条目质量分低于 0.3
- **THEN** 系统 SHALL 删除该条目
- **AND** SHALL NOT 因此删除知识库文档

### Requirement: 意图缓存不得用本地查询句正则拦截

意图缓存命中判定 MUST 使用既有相似度与质量分门槛（及短窗重复扣分），MUST NOT 调用或依赖按用户原文匹配「上一次/什么时候」等词的本地函数来丢弃或改写命中结果。

#### Scenario: 不再因上一次丢掉 create 缓存
- **WHEN** 用户输入含「上一次」且意图缓存 Top-1 为 `op=create`、分数与质量分达标
- **THEN** 系统 SHALL 按缓存命中规则处理（命中则采用或按短窗扣分未命中）
- **AND** SHALL NOT 仅因原文含「上一次」而忽略该 create 缓存

### Requirement: Intent cache is the sole data flywheel

系统 SHALL 将喂养意图缓存（Chroma 集合 `feeding_intents`：确认且落库成功后写入整份 CRUD 意图、图入口匹配命中、质量分与定时低分清理）作为仓库唯一保留的数据飞轮。系统 MUST NOT 再维护通识知识质量飞轮、Q&A 捷径飞轮或 care_alert prompt 对比样例飞轮。意图缓存清理与检索 MUST NOT 修改或依赖 `mother_baby_knowledge` / `qa_fast_path` 集合。

#### Scenario: Intent cache match still available

- **WHEN** 用户重复一句已成功缓存的独立喂养意图表述且相似度与质量门槛满足
- **THEN** 意图图入口 MAY 命中缓存并跳过或缩短分类路径（与既有意图缓存行为一致）

#### Scenario: No cross-writes to retired collections

- **WHEN** 意图缓存写入或定时清理执行
- **THEN** 系统 MUST NOT 更新 `mother_baby_knowledge` 或 `qa_fast_path` 文档

### Requirement: 意图缓存骨架不冻结绝对开始时间

写入意图缓存（含运行时成功后写入与管理端批量种子）时，对 create 类载荷系统 SHALL NOT 将某次执行时的绝对 `start_time` 作为可复用骨架长期冻结（写入前剥离或置空）。数量字段 MAY 保留作默认；本轮槽位覆盖或分类结果优先。查记录类缓存的时间窗字段不受本条强制清空（若业务需要可保留）。

#### Scenario: 再次命中不复用旧绝对时刻
- **WHEN** 用户曾确认「记录吃了120毫升配方奶」且写入缓存时执行时刻为 T1
- **AND** 之后用户再说无钟点的高度相似句并缓存命中
- **THEN** 落库所用 startTime SHALL 为覆盖后的本轮时间或执行时 now
- **AND** MUST NOT 静默复用 T1 作为 startTime

### Requirement: 查史缓存命中须通过 history_mode 门闩

当意图缓存近邻分数与质量分达标，且载荷为查史（含 `op=read` 或等价 history）时，系统在接受命中并跳过分类之前 MUST 用本轮用户原文的轻量语义线索与载荷 `history_mode`（`point`|`daily`；缺省视为 `point`）比对。当原文强线索指向 daily 而载荷为 point（或强线索指向 point 而载荷为 daily）时，系统 MUST 视为未命中并进入分类（或等价）路径，MUST NOT 免确认沿用该载荷。同 mode 线索一致或原文无明显 point/daily 强线索时，SHALL 允许照常命中以保留飞轮。

#### Scenario: 今天几次不得命中上一次点查缓存
- **WHEN** 用户说「今天喝水几次」（或语义等价的区间次数问）
- **AND** 向量近邻命中一条 `history_mode=point`（或未设 mode）的喝水查史缓存
- **THEN** 系统 SHALL 拒绝该命中
- **AND** SHALL 继续走分类 LLM（或图内等价分类路径）

#### Scenario: 同几次问法可复用 daily 缓存
- **WHEN** 用户再次说「今天喝水几次」
- **AND** 近邻命中 `history_mode=daily` 的查史缓存且分数质量达标
- **THEN** 系统 SHALL 允许命中并跳过分类

### Requirement: 查史写入改写文档须区分 point 与 daily

`rewrite_standalone_document`（或等价）在为 `op=read` 生成缓存文档时，当 `history_mode=daily` 时 MUST 使用区段/次数类独立句模板，MUST NOT 写成「上一次{事件}是什么时候」。当 `history_mode=point` 或缺省时，MAY 继续使用「上一次…是什么时候」类模板。

#### Scenario: daily 成功写入不用上一次句式
- **WHEN** 查史成功且 `history_mode=daily` 写入意图缓存
- **THEN** 缓存 document SHALL NOT 为「上一次{该事件}是什么时候」句式
---

### Requirement: 事件短说法为唯一意图向量飞轮单位

系统 SHALL 使用 Chroma 集合（可仍名 `feeding_intents`）存储 **短说法 → 事件** 映射：`document` 为单事件说法或别名，metadata 至少含 `event_id`、`event_name`、`kind`（parent|leaf）。系统 MUST NOT 再将「整句 → 整包多 events 意图 payload」作为可免确认回放的飞轮单位。

#### Scenario: 命中短说法只定事件
- **WHEN** 段文本与库内「尿尿了」短说法相似度 ≥ 0.72
- **THEN** 事件维 SHALL 采用对应 `event_id`
- **AND** SHALL NOT 因命中而直接免确认执行一份历史整包 multi-events 载荷

### Requirement: 相似度门槛 0.72

事件维向量检索采纳 MUST 要求相似度分数 ≥ **0.72**；低于该值 SHALL 视为未命中，并继续 EVENT 阶梯后续步骤（含 Go 备注反查与事件小 LLM 兜底）；若仍无稳定 `event_id` 则失败重说。MUST NOT 在分数不足时直接采用 Top-1 `event_id`。

#### Scenario: 分数不足
- **WHEN** Top-1 短说法 score &lt; 0.72
- **THEN** 系统 SHALL NOT 采用该条 event_id 作为高置信事件维结果
- **AND** SHALL 继续 Go 备注反查与（若仍未定）事件小 LLM，而非仅因低分立即终局失败

### Requirement: 确认后只写短说法

用户确认（或等价成功落库/成功查史执行）后，系统 MAY 将 **段级** 原文或规范化短句写入事件说法库并关联所确认叶子/父事件。在「拼装完整直执行」路径下，短说法写入 MUST 以**执行成功**为触发，MUST NOT 依赖 `leaf_confirm` 用户点头。MUST NOT 写入未拆分的复合整句作为 document。

#### Scenario: 复合句确认后分条写入
- **WHEN** 用户确认包含多段 create 的拼装结果且落库成功
- **THEN** 系统 MAY 为各段分别写入短说法
- **AND** MUST NOT 将整句复合原文作为单条 document 绑定单一叶子

#### Scenario: 直执行成功后写短说法
- **WHEN** 「睡醒了」无 leaf_confirm 直接结束睡眠落库成功
- **THEN** 系统 MAY 将段说法「睡醒了」写入短说法库关联睡眠
- **AND** MUST NOT 因未走 leaf_confirm 而拒绝写入

### Requirement: 发版清空重建不迁旧整包

上线本能力时系统 SHALL 支持一次性清空该集合（如既有 `CLEAR_FEEDING_INTENTS_ON_STARTUP` / `reset_collection`），并 SHALL 以事件字典名与别名种子重建短说法。MUST NOT 将旧整包意图 payload 自动迁移为新条。

#### Scenario: 清空后无旧串台条
- **WHEN** 运维执行清空并完成种子灌入
- **THEN** 库中 SHALL NOT 残留「换尿布，发现拉臭臭了」→ 整包 create 拉屎 类旧载荷可被整句复合输入免确认回放

### Requirement: 命中须打对照日志

事件维向量命中时，系统 SHALL 记录段原文（或查询文本）、库内 `document`、score、event_id（及可选 vector id），便于排查与灌种。

#### Scenario: 日志含库原文
- **WHEN** 事件维向量命中成功
- **THEN** 日志 SHALL 同时包含查询侧文本与匹配到的数据库 document 原文
---

### Requirement: 飞轮 document 须为整段原文

各意图飞轮集合的 `document` MUST 为段级完整原文（或等价完整单句口语）。系统 MUST NOT 以短关键词（如单独「多久了」）作为主命中 document 策略。匹配阈值 MUST 从严：宁可未命中进入冷路径，也 MUST NOT 接受高风险短词误命中。

#### Scenario: 整段写入数量飞轮
- **WHEN** QTY 小 LLM 从「喂了差不多一百二」解析出 quantity 并采用
- **THEN** 系统 SHALL 可用该整段原文作为 document 写入数量飞轮

### Requirement: 分层飞轮清单

系统 SHALL 支持（可分阶段落地）以下整段飞轮层，且各层独立集合或等价隔离空间：OP 轨、事件、数量、R·数据源（record|predict）、R·record 播报、R·predict 播报、U/D 定位策略。定位策略 payload MUST NOT 直接持久化设备相关 `historyId`。

#### Scenario: OP 命中跳过 OP LLM
- **WHEN** 段原文命中 OP 飞轮且 payload 为合法 create|read|update|delete|exit|other
- **THEN** 系统 SHALL 采用该轨且 MUST NOT 为此再调用 OP 分类小 LLM

### Requirement: 数量维须支持飞轮

当存在数量线索且规则未能抽出 quantity 时，系统 SHALL 可调用 QTY 小 LLM，并 SHALL 将整段原文与 quantity 写入数量飞轮供热路径复用。完全无数量线索时，number 叶缺量追问 MUST NOT 写入数量飞轮。

#### Scenario: 口语量冷路径回写
- **WHEN** 「吃了差不多一瓶」经 QTY LLM 得到 quantity 并采用
- **THEN** 系统 SHALL 将该段写入数量飞轮
- **AND** 再次相同段原文时热路径 MAY 跳过 QTY LLM

### Requirement: 热路径少 LLM 目标

当某段所需飞轮层（OP、事件、数量、R 子维、定位策略等）均合法命中，且时间由规则满足时，系统 SHOULD 不调用对应维小 LLM 即可完成该段主路径。时间规则未满足时仍 MAY 调用 TIME LLM（不受「数量飞轮已命中」影响）。 The system SHALL satisfy this requirement.

#### Scenario: R 问答飞轮齐备
- **WHEN** 「睡了多久了」命中 OP=read、source=record 与 record 播报飞轮，且查史窗由规则可得
- **THEN** 系统 MAY 不调用 OP/R 播报小 LLM 完成播报主路径

### Requirement: R·predict 整段飞轮层

系统 SHALL 维护独立（或等价隔离）的预测两维整段飞轮集合，document 为段完整原文，payload 含合法 predict_channel（active|next）与 time_answer（clock|remain）。该层与 OP 轨飞轮、R·source 飞轮 MUST 分离。

#### Scenario: 还有多久醒来可飞轮跳过预测 LLM
- **WHEN** 「还有多久醒来」已判定 read+predict，且预测飞轮命中合法两维
- **THEN** 系统 SHALL 采用该两维进入预测播报主路径
- **AND** MUST NOT 仅为该两维再调用预测维小 LLM

### Requirement: U/D 定位整段飞轮层

系统 SHALL 维护 U/D 定位策略整段飞轮，document 为段完整原文，payload 为策略码（不含设备相关 historyId）。命中后 SHALL 按策略查史选行；无法唯一定位时 SHALL 段级澄清。

#### Scenario: 定位飞轮不写 historyId
- **WHEN** 定位维 LLM 或规则确定选行策略并回写飞轮
- **THEN** 写入 payload MUST NOT 包含具体 historyId
- **AND** 执行时 SHALL 按策略码现查历史行

### Requirement: R·record 播报层须整段

R·record 播报飞轮（含演进自 history_speak 的集合）MUST 遵守整段 document 策略，与 OP/数量等层一致，MUST NOT 以短关键词为主策略。

#### Scenario: 与 OP 同严的整段策略
- **WHEN** 向 R·record 播报飞轮写入或检索
- **THEN** document MUST 为段整句原文且命中阈值从严

### Requirement: 数量层规则先于飞轮

分层飞轮中的数量层 MUST 在本地规则未能抽出 quantity 后再检索飞轮；MUST NOT 以飞轮结果覆盖已成功的规则抽出值（除非另行产品规定校验冲突，本期不做冲突改写）。

#### Scenario: 规则已抽出则不用飞轮改写
- **WHEN** 规则从「吃了120毫升」抽出 quantity=120
- **THEN** 系统 SHALL 采用 120
- **AND** MUST NOT 用飞轮中的其它 quantity 覆盖该值

### Requirement: 备注层纳入分层飞轮

系统 SHALL 将备注整段飞轮视为独立层（与 OP、事件、数量、R·source 等隔离）。该层仅服务写库相关轨（create/update 等），read 轨 MUST NOT 依赖或写入该层。

#### Scenario: 备注层与 OP 隔离
- **WHEN** 向备注飞轮写入或检索
- **THEN** document MUST 为段整句
- **AND** 不得写入 op_rail 或 read_source 作为该层权威载荷

### Requirement: 时间层纳入分层飞轮

系统 SHALL 将时间整段飞轮（相对配方）纳入分层飞轮清单，与 OP、事件、数量、R 子维、定位等隔离。时间层 payload MUST 为相对配方，MUST NOT 以绝对 Unix 为主缓存。

#### Scenario: 清单含时间层
- **WHEN** 描述或实现分层飞轮集合
- **THEN** SHALL 包含时间层（相对配方）
- **AND** 该层 MUST NOT 以绝对 Unix 对作为权威载荷

### Requirement: 热路径可含时间飞轮

当某段所需飞轮层（含时间相对配方层）均合法命中且物化成功时，系统 SHOULD 不调用对应维小 LLM（含 TIME LLM）即可完成该段主路径中的时间槽填充。规则已完整抽出时间时 MAY 不读时间飞轮。 The system SHALL satisfy this requirement.

#### Scenario: 时间飞轮齐备跳过 TIME LLM
- **WHEN** create 段规则未抽出时间，但时间飞轮命中合法配方并物化成功
- **THEN** 系统 MUST NOT 为此再调用 TIME 小 LLM
---

### Requirement: 查史播报须有独立关键字飞轮

系统 SHALL 使用独立于 `feeding_intents` 与 `feeding_type_cues` 的 Chroma 集合（如 `feeding_history_speak_cues`）存储短关键字到查史播报策略：`point_pick`（`latest`|`prefer_completed`）与 `open_speak`（`elapsed`|`in_progress`）。系统 MUST NOT 将该集合用于整包 multi-events 回放，MUST NOT 与类型/事件飞轮混存同一匹配空间。

#### Scenario: 关键字命中带齐两维
- **WHEN** 用户 history 点查句命中查史播报飞轮且 payload 两维均合法
- **THEN** 系统 SHALL 采用该 `point_pick` 与 `open_speak` 且 MUST NOT 为此再调用查史播报小 LLM

### Requirement: 缺维须调用查史播报小 LLM

当 read·record 点查路径上播报飞轮未命中，或命中但策略维缺省/非法时，系统 SHALL 调用查史播报小 LLM（提示词在 `prompts/system.py`），经 SSE 真流式并透出中文 reasoning。飞轮 document MUST 为段整句。系统 MUST NOT 在缺维时静默默认 prefer_completed。调用 MUST NOT 写入 rule_gap。

#### Scenario: 未命中整段飞轮走 LLM
- **WHEN** 点查段未命中查史播报整段飞轮
- **THEN** 系统 SHALL 调用查史播报小 LLM 解析播报/选行策略
- **AND** 成功采用后 MAY 以该段整句写入飞轮

### Requirement: 点查按两维选行与进行中话术

在 history 点查（非 daily）选答时，系统 SHALL 按 `point_pick` 从候选行选一条：`latest` 为开始时间最近（进行中可胜出）；`prefer_completed` 为优先最近已完成、否则最近进行中。当选中行无有效结束时间时，系统 SHALL 按 `open_speak` 播报：`elapsed` 为已持续时长（now−start）；`in_progress` 为正在进行中口径（MAY 拼接进行中 ETA）。选中行有有效结束时，计时类 SHALL 继续用 end−start 用时话术。

#### Scenario: 多久了选最近进行中并报已持续
- **WHEN** `point_pick=latest` 且 `open_speak=elapsed`，候选中最近一行为进行中睡眠、更早有已完成睡眠
- **THEN** `content` SHALL 基于该进行中行
- **AND** SHALL 表达已持续/已睡约时长（而非仅答更早完成记录的用时）

#### Scenario: 上次仍可优先已完成
- **WHEN** `point_pick=prefer_completed` 且存在已完成与进行中
- **THEN** `content` SHALL 基于最近已完成记录作答

### Requirement: 查史播报飞轮 Admin

系统 SHALL 提供管理端 HTTP API（如 `/v1/admin/history-speak-cache`）支持列表、bulk（同 document 跳过）、dedupe、删除。鉴权与意图/类型缓存 admin 同级。写入 MUST NOT 因缺口箱自动发生。

#### Scenario: bulk 写入策略关键字
- **WHEN** 管理端 bulk 写入 document「多久了」与合法两维
- **THEN** 后续同线索点查 SHALL 可热路径命中该策略

### Requirement: 查史播报飞轮禁止短关键词主策略

查史播报飞轮 MUST NOT 以短关键词作为主 document 策略；存量短词种子 SHOULD 迁移为整句或清除，以免与「宁可不中不可错中」冲突。

#### Scenario: 拒绝以单独多久了为权威种子策略
- **WHEN** 管理端或运行时写入查史播报飞轮
- **THEN** 权威加速路径 SHALL 以完整段原文为准，而非单独「多久了」短词作为推荐主策略

### Requirement: 查史播报飞轮硬切整段 document

查史点查播报策略飞轮（history_speak / read_speak）的 document MUST 为用户段级完整原文。系统 MUST NOT 以短关键词（如单独「多久了」「上次」）作为主命中或主回写策略。匹配阈值 MUST 从严：宁可未命中走播报维 LLM，也 MUST NOT 接受高风险短词误命中。

#### Scenario: 整句命中播报策略
- **WHEN** 用户段原文为「睡了多久了」且飞轮中存在同文（或等价整段）document，payload 含合法 point_pick 与 open_speak
- **THEN** 系统 SHALL 采用该策略且 MUST NOT 为此再调用播报策略小 LLM

#### Scenario: 禁止短词回写
- **WHEN** 播报策略小 LLM 成功解析 point_pick 与 open_speak
- **THEN** 系统 SHALL 以当前段完整原文写入飞轮
- **AND** MUST NOT 仅将抽取出的短关键词列表作为主 document 写入

### Requirement: 旧短词种子失效

系统 SHALL 在硬切后使既有短关键词形态的播报飞轮条目不再作为热路径主命中来源（清空集合，或检索时拒绝过短/非整段 document）。发版 MUST 提供整句种子（至少覆盖「睡了多久了」类点查话术）。

#### Scenario: 短词条目不热命中
- **WHEN** 库中仅残留 document=「多久了」的旧条目且用户输入为更长复合句
- **THEN** 系统 MUST NOT 仅凭该短词高相似而采用播报策略（应未命中或落入冷路径 LLM）
---

### Requirement: 数量维规则优先再飞轮

数量解析 MUST 按顺序：本地规则抽出 quantity；规则未得则检索数量整段飞轮；仍未得且存在真数量线索时 MAY 调用 QTY 小 LLM，成功采用后 SHALL 以段整句原文写入数量飞轮。完全无数量线索时，number 叶缺量追问 MUST NOT 写入数量飞轮。

#### Scenario: 口语量二次跳过 QTY LLM
- **WHEN** 「吃了差不多一百二」首次经 QTY LLM 得到 quantity 并回写飞轮
- **AND** 再次相同段原文且规则仍抽不出
- **THEN** 系统 SHALL 可从数量飞轮命中 quantity
- **AND** MUST NOT 为此再调用 QTY 小 LLM

### Requirement: 数量线索禁止裸中文数词

数量线索检测 MUST NOT 将孤立的「一」「二」等中文数词（未贴毫升/ml，且不在吃了/喝了/喂了后）视为真数量线索。

#### Scenario: 下一次不触发 QTY LLM
- **WHEN** 段原文为「下一次喂养是什么时候」且规则未抽出 quantity
- **THEN** 系统 MUST NOT 仅因含「一」而调用 QTY 小 LLM

### Requirement: 备注整段飞轮

系统 SHALL 支持备注整段飞轮：document 为段完整原文，payload 含 remark（允许空字符串表示已确认无明细）。事件已定且非 read 轨时：已有别名/反查备注可跳过 LLM；否则飞轮优先，未命中再明细备注 LLM，成功后整段回写。

#### Scenario: 空备注二次跳过备注 LLM
- **WHEN** 某 create 段经备注 LLM 得到空 remark 并写入飞轮
- **AND** 再次相同段原文且无更高优先级已有备注
- **THEN** 系统 SHALL 可采用飞轮空备注
- **AND** MUST NOT 为此再调用明细备注小 LLM

### Requirement: 读路径跳过备注与数量维

当段顶层轨为 read（含 read_source 为 record 或 predict）时，系统 MUST NOT 调用明细备注小 LLM，MUST NOT 调用 QTY 小 LLM，MUST NOT 为该段写入数量/备注飞轮。

#### Scenario: 预测问句不跑备注数量
- **WHEN** 段判定为 read 且 read_source=predict
- **THEN** 解析路径 MUST NOT 发起备注或数量维 LLM
---

### Requirement: 时间相对配方飞轮对各 CRUD 轨同等读写

当段需要相对时间解析（含钟点或相对口语，且非「仅日词已由本地规则解决」）时，系统 SHALL 对 create、read、update、delete 各轨同等检索与回写时间相对配方飞轮（`feeding_time_cues` 或等价）。飞轮载荷 MUST 为可校验相对配方；MUST NOT 以绝对 Unix 作为主缓存载荷。点查且 `ignore_time_range` 为真时，系统 MAY 跳过时间窗解析与飞轮。

#### Scenario: read 轨可命中飞轮
- **WHEN** 用户以相对时间口语查史（非仅日词短路），且飞轮中已有同段或高置信匹配的相对配方
- **THEN** 系统 SHALL 物化该配方得到当次 unix 窗
- **AND** MUST NOT 仅因轨为 read 而跳过飞轮检索

#### Scenario: 冷路径 LLM 后各轨可回写
- **WHEN** 任意 CRUD 轨上 TIME 小 LLM 产出合法可物化相对配方
- **THEN** 系统 SHALL 允许将该配方写入时间飞轮（document 为约定段文）
- **AND** MUST NOT 仅因轨为 read 而禁止回写

### Requirement: 日词或飞轮命中时 TIME 维禁止调 LLM

当本地日词规则已填窗，或时间飞轮高置信命中并成功物化时，该段 TIME 维 MUST NOT 再调用 TIME 小 LLM。TIME LLM 仅在上述均未解决时作为冷路径；不保证全部同义改写免 LLM。

#### Scenario: 飞轮命中免 LLM
- **WHEN** 段相对时间飞轮检索命中且物化成功
- **THEN** 系统 MUST NOT 再调用 TIME 小 LLM 解析该段时间
---

### Requirement: 时间飞轮仅缓存相对配方

系统 SHALL 支持时间整段飞轮（如 `feeding_time_cues`）：`document` 为段完整原文，payload 为相对时间配方（含 kind 与 points / duration_minutes 等约定字段）。payload MUST NOT 以绝对 `start_time`/`end_time` Unix 秒作为主缓存内容。系统 MUST NOT 实现「仅同日历日有效的绝对 Unix TTL」作为本维主策略。

#### Scenario: 回写不含绝对 Unix 主字段
- **WHEN** TIME 小 LLM 产出合法相对配方并被采用
- **THEN** 系统 SHALL 以段整句为 document 写入时间飞轮
- **AND** 写入 payload MUST 为相对配方
- **AND** MUST NOT 仅以绝对 Unix 对作为该条权威载荷

### Requirement: 规则优先再飞轮再 LLM

时间解析 MUST 按顺序：本地规则产出可用起止则采用；否则检索时间飞轮，命中合法配方后按当前 Asia/Shanghai 物化为 Unix；仍未得且存在时间线索时 MAY 调用 TIME 小 LLM。仅当 LLM 产出可校验的相对配方时 SHALL 整段回写飞轮；仅有 Unix、无合法配方时当次 MAY 用于落库但 MUST NOT 回写时间飞轮。

#### Scenario: 跨日同句跳过 TIME LLM
- **WHEN** 「昨晚八点喂了」首次经 TIME LLM 写入合法相对配方
- **AND** 次日再次相同段原文且规则仍未完整抽出
- **THEN** 系统 SHALL 可从时间飞轮命中配方并物化为该次「昨晚 20:00」对应 Unix
- **AND** MUST NOT 为此再调用 TIME 小 LLM

#### Scenario: 仅 Unix 不写飞轮
- **WHEN** TIME LLM 仅返回可用 Unix 且无合法相对配方
- **THEN** 系统 MAY 将该 Unix 用于当次落库
- **AND** MUST NOT 将该结果写入时间飞轮

### Requirement: 读路径跳过时间飞轮

当段顶层轨为 `read`（含 read_source 为 record 或 predict）时，系统 MUST NOT 检索或写入时间飞轮以解析落库钟点。

#### Scenario: 预测问句不跑时间飞轮
- **WHEN** 段判定为 read 且 read_source=predict
- **THEN** 解析路径 MUST NOT 为该段读写时间飞轮
---

### Requirement: TYPE 维关键字向量为类型飞轮单位

系统 SHALL 使用独立于事件短说法库的 Chroma 集合（如 `feeding_type_cues`）存储 **类型关键字 → TYPE 结果**：`document` 为短关键字或短说法，metadata/payload 至少含 `target_type`、`op`，history 时含 `history_mode`。系统 MUST NOT 将该集合用于整包 multi-events 免确认回放，MUST NOT 与 `feeding_intents` 事件短说法混存同一匹配空间。

#### Scenario: 命中关键字只定类型
- **WHEN** 段文本与库内关键字「多久了」相似度不低于实现所定门槛（默认与事件短说法门槛一致，如 0.72）
- **THEN** 系统 SHALL 采用该条 payload 的 `target_type`/`op`/`history_mode` 填入 TYPE 维
- **AND** SHALL NOT 因该命中而回放历史整包 multi-events 载荷

### Requirement: TYPE 冷路径同次 LLM 产出确认标志与关键字

当类型关键字库未命中且无可用句级 `target_type` 时，系统 SHALL 调用 TYPE 小 LLM（提示词在 `prompts/system.py`），同一次输出 MUST 包含：枚举内 `target_type`、可选 `op`/`history_mode`、布尔 `need_confirm`、字符串数组 `keywords`。调用 MUST 经 SSE 真流式并透出中文 reasoning。MUST NOT 借本调用输出完整多 events 落库 JSON。MUST NOT 仅因句内含「睡」「吃」等弱喂养词而跳过本调用并默认 create。

#### Scenario: 睡了多久了走 TYPE LLM
- **WHEN** 用户输入「睡了多久了」且类型关键字库未命中
- **THEN** 系统 SHALL 调用 TYPE 小 LLM
- **AND** MUST NOT 因段内含「睡」而直接判定 feeding+create

#### Scenario: 同次带出 keywords
- **WHEN** TYPE 小 LLM 返回可用类型结果
- **THEN** 响应 JSON SHALL 含 `keywords` 数组（可为空）与 `need_confirm`

### Requirement: 高置信写入与确认后写入

当 TYPE LLM 返回 `need_confirm=false` 时，系统 SHALL 采用其类型结果继续后续维，并 SHALL 将非空 `keywords` 逐条写入类型关键字库（同一 payload）。当 `need_confirm=true` 时，系统 MUST 先完成用户确认，确认通过后 MUST 再按 `keywords`（或确认所采纳结果对应关键字）写入类型库。写入 MUST NOT 使用未拆分的复合整句作为唯一 document。

#### Scenario: 高置信直灌关键字
- **WHEN** TYPE LLM 对「睡了多久了」给出 history+read 且 `need_confirm=false` 与 keywords 含「多久了」
- **THEN** 系统 SHALL 将「多久了」写入类型库并关联 history+read
- **AND** MUST NOT 要求用户再确认类型后才写入

#### Scenario: 需确认则确认后写
- **WHEN** TYPE LLM 返回 `need_confirm=true`
- **THEN** 系统 SHALL 向用户确认类型意图
- **AND** 仅在用户确认后 SHALL 写入 keywords 到类型库

### Requirement: SHAPE 并入 TYPE

系统 MUST NOT 再将 SHAPE 作为独立于 TYPE 的必经小 LLM 维。计时开表/结束/查史等形态 SHALL 由 TYPE 飞轮命中或 TYPE LLM 的 `op`（及等价 action）表达。独立 `dimension=shape` 的规则缺口写入 MUST NOT 再作为主路径行为。

#### Scenario: 睡醒了由 TYPE 定 end
- **WHEN** 「睡醒了」经 TYPE 飞轮或 TYPE LLM 定为 `op=end`（或等价结束）
- **THEN** 后续拼装与执行 SHALL 走结束计时路径
- **AND** MUST NOT 要求再调用独立 SHAPE 小 LLM 才能结束

### Requirement: OP 整段飞轮替代 TYPE 短词飞轮

系统 SHALL 使用整段原文飞轮判定 `create|read|update|delete|exit|other`。热路径命中合法 OP 时 MUST 跳过 OP 分类小 LLM。系统 MUST NOT 继续以短关键词 TYPE 飞轮作为主分类加速手段。

#### Scenario: 整段命中 read
- **WHEN** 段「睡了多久了」命中 OP 飞轮且 payload 为 read
- **THEN** 系统 SHALL 采用 read 轨且 MUST NOT 再走短关键词 TYPE 飞轮主路径
---

### Requirement: 类型向量列表接口

系统 SHALL 提供管理用 HTTP 接口列出类型关键字集合（如 `feeding_type_cues`）中的条目，至少包含向量 id、document、payload 摘要（含 `target_type`/`op`/`history_mode`）。接口鉴权与事件短说法 admin 同级（内网调用）。本接口 MUST NOT 写入 MySQL。

#### Scenario: 分页列出类型关键字
- **WHEN** 管理端请求类型向量列表
- **THEN** 响应 SHALL 含 items 与分页信息
- **AND** 每项 SHALL 可区分 document 与类型 payload

### Requirement: 类型向量批量写入

系统 SHALL 提供批量 upsert 接口：每项含 document 与类型 payload（`target_type`/`op`/`history_mode`）。对已存在相同 document（规范化规则与事件侧一致）MUST **跳过**而非覆盖。确认词与空句 MUST NOT 写入。响应 MUST 区分新增与跳过。本接口 MUST NOT 写入 MySQL。

#### Scenario: 新关键字写入
- **WHEN** bulk 提交 document「多久了」与 history+read payload 且库中无同 document
- **THEN** 系统 SHALL 将其写入类型集合

#### Scenario: 同 document 跳过
- **WHEN** bulk 提交已存在的 document
- **THEN** 系统 SHALL 跳过该条并在响应中计入 skipped
- **AND** MUST NOT 覆盖已有 payload

### Requirement: 类型向量整理重复与删除

系统 SHALL 提供整理重复接口：相同规范化 document 每组保留一条（保留规则对齐事件侧：较高质量分、较早创建等）。系统 SHALL 提供按向量 id 删除接口。删除后该 id MUST NOT 再参与 TYPE 匹配。

#### Scenario: 去重删除多余
- **WHEN** 管理端调用类型向量 dedupe 且存在重复 document
- **THEN** 响应 SHALL 列出被删除条目
- **AND** 每组 MUST 仅保留一条

#### Scenario: 按 id 删除
- **WHEN** 管理端删除某类型向量 id
- **THEN** 后续 TYPE 匹配 MUST NOT 再命中该 id
---

### Requirement: 意图向量列表接口

系统 SHALL 提供管理用 HTTP 接口，列出 `feeding_intents` 中条目，至少包含向量 id、document、quality_score、payload 摘要（或完整 payload）。接口 MUST 需与现有管理/服务间调用约定对齐（如仅内网或管理密钥；具体鉴权与 Go Hub 侧 Admin JWT 配合）。本接口 MUST NOT 写入 MySQL。

#### Scenario: 列出缓存条目
- **WHEN** 管理调用方请求意图向量列表
- **THEN** 响应 SHALL 包含至少一条字段完整的条目结构（库空时可为空列表）
- **AND** SHALL NOT 要求或写入兄弟仓 MySQL

### Requirement: 意图向量批量写入

系统 SHALL 提供批量 upsert 接口：每项含 document 与 payload（含 `target_type`/`events` 等），写入或更新 Chroma `feeding_intents`，质量分默认与运行时写入一致。确认词 document MUST NOT 写入。本接口 MUST NOT 同步 MySQL。

#### Scenario: 批量灌入种子
- **WHEN** 管理方提交两条合法 document+payload
- **THEN** 系统 SHALL 将二者写入或更新 `feeding_intents`
- **AND** 后续用户输入与种子高度相似时 MAY 命中缓存（仍受相似度与质量分门槛约束）

### Requirement: 意图向量按 id 删除

系统 SHALL 提供按向量 id 删除 `feeding_intents` 条目的接口。删除成功后该 id MUST NOT 再参与匹配。本接口 MUST NOT 以 MySQL 成功为前置条件。

#### Scenario: 删除错误种子
- **WHEN** 管理方删除某错误向量 id
- **THEN** 该 document 不得再以该 id 被检索命中
- **AND** 高度相似的错误说法 MUST NOT 再因该条免确认执行（除非仍存在其他匹配条目）

### Requirement: 管理端重复以 document 原文全等为准

系统 SHALL 将管理端「重复」定义为：两条意图缓存的 `document` 在去除首尾空白后字符串完全相等。系统 MUST NOT 仅凭 embedding 相似度或 payload 字段判定管理端重复。

#### Scenario: 文案相同即重复
- **WHEN** 两条条目的 document 去首尾空白后均为「宝宝喝了奶」
- **THEN** 系统 SHALL 视二者为重复，无论 payload 或 quality_score 是否不同

#### Scenario: 文案不同不重复
- **WHEN** 两条 document 分别为「宝宝喝了奶」与「宝宝喝奶了」
- **THEN** 系统 MUST NOT 因语义相近而在管理端将其视为重复

### Requirement: 管理 bulk 跳过已有相同 document

管理端批量写入接口对已存在于 `feeding_intents` 中、或同批请求内已处理过的相同 document（按上条定义）MUST **跳过**写入，MUST NOT 覆盖已有条目的 payload 或 quality_score。新 document 仍 MUST 写入。确认词与空句 MUST NOT 写入，并计入失败或等价未写入说明。响应 MUST 区分新增与跳过（至少包含可枚举的 skipped 条目，含 document；宜含 index / existing_id），供管理 UI 展示。

#### Scenario: 库中已有同文案则跳过
- **WHEN** 库中已有 document「宝宝喝了奶」，管理方 bulk 再提交同 document 的种子
- **THEN** 系统 MUST NOT 更新该条
- **AND** 响应 SHALL 将该项列入 skipped（或等价字段）

#### Scenario: 新文案仍写入
- **WHEN** 管理方 bulk 提交库中不存在的 document「宝宝吃了辅食」及合法 payload
- **THEN** 系统 SHALL 将其写入 `feeding_intents`
- **AND** 响应 SHALL 体现新增成功

#### Scenario: 同批内重复只落一条
- **WHEN** 单次 bulk 请求中连续两项 document 去空白后相同
- **THEN** 系统 SHALL 至多写入一条
- **AND** 其余 SHALL 列入 skipped

### Requirement: 管理端整理重复 document

系统 SHALL 提供管理接口，扫描 `feeding_intents`，将 document 去空白后相同的条目归为一组；每组 MUST 保留恰好一条，并删除其余。保留规则 MUST 优先较高 `quality_score`，同分 MUST 优先较早 `created_at`，再同分 MUST 以稳定次序（如 id 字典序）打破平局。响应 MUST 列出被删除条目（至少 id 与 document），供管理 UI 弹窗展示。本接口 MUST NOT 写入 MySQL。

#### Scenario: 三份同文案删其二
- **WHEN** 库中存在三条 document 均为「喝水」的条目且管理方触发整理重复
- **THEN** 系统 SHALL 仅保留一条
- **AND** 响应 SHALL 包含两条被删记录的 id 与 document

#### Scenario: 无重复时不删
- **WHEN** 库中所有 document 去空白后互不相同且管理方触发整理重复
- **THEN** 系统 MUST NOT 删除任何条目
- **AND** 响应中的 deleted 列表 SHALL 为空

### Requirement: 管理列表按 created_at 新到旧分页

系统 SHALL 在管理端列出 `feeding_intents` 时，先按条目 metadata 的 `created_at` **降序**（新→旧）排列全部条目，再应用请求的 `offset`/`limit` 分页。响应中的 `items` 顺序 MUST 与该排序一致。缺失或空字符串的 `created_at` MUST 排在所有具备非空 `created_at` 的条目之后。`created_at` 相同（或同为空）时 MUST 以稳定次序（如 id 字典序升序）打破平局。本要求 MUST NOT 改变运行时意图匹配、整理重复保留规则，或 bulk/delete 语义。

#### Scenario: 首页先出现较新写入
- **WHEN** 库中存在两条条目，其 `created_at` 分别为较早与较晚的 ISO 时间，且管理方请求 `offset=0` 的列表
- **THEN** 响应 `items` 中较晚 `created_at` 的条目 SHALL 排在较前 `created_at` 的条目之前

#### Scenario: 分页在全局时间序上切片
- **WHEN** 库中条数大于 `limit`，管理方先请求 `offset=0` 再请求下一页
- **THEN** 两页拼接后的顺序 SHALL 等同于按 `created_at` 降序的全局顺序（中间无乱序插入）

#### Scenario: 空 created_at 沉底
- **WHEN** 库中同时存在带非空 `created_at` 与空 `created_at` 的条目
- **THEN** 带非空 `created_at` 的条目 SHALL 全部排在空 `created_at` 条目之前
---

### Requirement: 意图向量列表展示序号

运维 Hub 意图向量管理页 SHALL 在表格第一列展示序号，便于运维确认当前列表条数与位置。序号 MUST 为当前请求分页下的连续编号（`offset + 行序`，从 1 起算）。页面 MUST 继续展示总条数（如「共 N 条」）。

#### Scenario: 首列可见序号
- **WHEN** 运维打开意图向量缓存页且列表非空
- **THEN** 表格第一列 SHALL 为序号
- **AND** 首行序号 SHALL 为 offset+1（默认首页为 1）

### Requirement: Hub 整理重复并弹窗展示删除结果

运维 Hub SHALL 提供「整理重复」操作，调用管理端整理接口（经 voice admin 代理）。完成后 MUST 以弹窗或等价模态展示被删除条目（至少 id 与 document）；若无删除 MUST 明确提示无重复。完成后 MUST 刷新列表。重复判定以服务端 document 原文全等为准，Hub MUST NOT 自行用相似度判重。

#### Scenario: 有重复时弹出删除列表
- **WHEN** 库中存在相同 document 的多条且运维点击整理重复
- **THEN** Hub SHALL 展示被删条目的 id 与 document
- **AND** 列表刷新后同文案至多保留一条对应行

#### Scenario: 无重复时提示
- **WHEN** 库中无相同 document 且运维点击整理重复
- **THEN** Hub SHALL 提示无重复（或 deleted 为空的等价说明）
- **AND** MUST NOT 误报已删除条目

### Requirement: Hub 批量上传展示新增与跳过

运维 Hub 提交批量种子后，MUST 展示新增条数，并在存在跳过时以弹窗或等价方式列出跳过的 document（拒绝文案相同）。Hub MUST NOT 将跳过展示为写入成功。

#### Scenario: 含重复文案的批量结果
- **WHEN** 批量 JSON 中含库中已有的相同 document 与全新 document
- **THEN** Hub SHALL 表明有新增成功项
- **AND** SHALL 列出被跳过的相同文案（不得仅显示「全部成功」而隐瞒跳过）
---

### Requirement: 使用 search_events 检索

`match_event_by_vector` SHALL 调用 `EventVectorStore.search_events`（或经该实现的等价公开方法），不得调用不存在的 `search` 方法。

#### Scenario: 向量匹配不再 AttributeError
- **WHEN** 用户输入非空且事件向量库已初始化
- **THEN** 向量匹配节点 SHALL NOT 抛出 `'EventVectorStore' object has no attribute 'search'`
- **AND** SHALL 使用 `search_events` 的返回列表继续置信度分支

### Requirement: 使用 score 作为置信度

向量匹配置信度 SHALL 基于 `search_events` 返回的 `score` 字段（0–1 相似度），不得假定存在 Milvus 风格的 `distance` 键并对其做错误的 L2 归一化。

#### Scenario: 高/中置信分支可读 score
- **WHEN** `search_events` 返回至少一条含 `score` 与 `metadata` 的结果
- **THEN** 节点 SHALL 用该 `score` 与现有高/中置信阈值比较并路由
---
---

### Requirement: 知识匹配次数统计

系统 SHALL 在每次检索时，增加被匹配知识的 match_count。

#### Scenario: 知识被匹配后计数增加
- **WHEN** 用户检索到某个知识并用于生成回答
- **THEN** 该知识的 match_count 增加 1
---

### Requirement: Care-alert fixed intents update knowledge quality scores

系统 SHALL 允许护理留意固定意图反馈更新 `mother_baby_knowledge` 的质量分：`follow_up` 等价于正面反馈（quality_score 提升规则与 feedback=1 一致），`ignore` 等价于负面反馈（与 feedback=-1 一致）。更新 MUST 针对 analyze 阶段记录的知识文档 id；无 id 时 SHALL NOT 报错中断 ACK。

#### Scenario: follow_up updates like thumbs up
- **WHEN** care-alert feedback intent 为 follow_up 且存在关联 knowledge_ids
- **THEN** 系统对这些文档执行与 feedback=1 等价的质量分更新

#### Scenario: ignore updates like thumbs down
- **WHEN** care-alert feedback intent 为 ignore 且存在关联 knowledge_ids
- **THEN** 系统对这些文档执行与 feedback=-1 等价的质量分更新
---

### Requirement: 管理员可以删除文档

系统 SHALL 提供 DELETE `/v1/knowledge/{doc_id}` 接口，删除文档及其所有向量。

#### Scenario: 删除文档成功
- **WHEN** 管理员发起 DELETE 请求删除文档
- **THEN** 系统返回 200 状态码，文档和向量已删除

### Requirement: 获取知识库统计信息

系统 SHALL 提供 `/v1/knowledge/stats` 接口，返回文档数、向量数、分类分布等统计信息。

#### Scenario: 获取统计信息
- **WHEN** 管理员发起 GET 请求到 `/v1/knowledge/stats`
- **THEN** 系统返回文档总数、向量总数、各分类文档数

### Requirement: 获取所有知识分类

系统 SHALL 提供 `/v1/knowledge/categories` 接口，返回所有知识分类列表。

#### Scenario: 获取分类列表
- **WHEN** 管理员发起 GET 请求到 `/v1/knowledge/categories`
- **THEN** 系统返回分类列表，包含分类名称和文档数
---
---

### Requirement: Vue 前端独立目录隔离

前端代码 SHALL 放置在独立的 `web/` 目录下，与 Python 服务端代码完全隔离。

#### Scenario: 前端目录结构
- **WHEN** 查看项目根目录
- **THEN** `web/` 目录独立存在，包含 `src/`、`public/`、`dist/` 等子目录

### Requirement: 知识管理后台页面

前端 SHALL 提供知识管理后台页面，支持文档上传、列表查看、编辑和删除。

#### Scenario: 上传知识文档
- **WHEN** 管理员在后台页面选择 MD 文件并点击上传
- **THEN** 文件被上传到服务器，页面显示上传成功提示

#### Scenario: 查看文档列表
- **WHEN** 管理员进入知识管理页面
- **THEN** 页面显示所有文档列表，支持分页和筛选

#### Scenario: 删除文档
- **WHEN** 管理员点击文档的删除按钮并确认
- **THEN** 文档被删除，页面刷新显示更新后的列表

### Requirement: 知识库统计仪表盘

前端 SHALL 提供仪表盘页面，展示知识库统计信息和反馈趋势。

#### Scenario: 查看统计数据
- **WHEN** 管理员进入仪表盘页面
- **THEN** 页面显示文档总数、向量总数、各分类统计

#### Scenario: 查看反馈趋势
- **WHEN** 管理员进入仪表盘页面
- **THEN** 页面显示反馈趋势图表（按时间维度）

### Requirement: 前端构建产物由 FastAPI 托管

前端构建产物 SHALL 放置在 `web/dist/` 目录，由 FastAPI 静态文件服务托管。

#### Scenario: 访问前端页面
- **WHEN** 用户访问 Python 服务的根路径
- **THEN** FastAPI 返回前端构建的静态文件
---
---

### Requirement: Full tree and leaf view separation

系统 MUST 在事件字典缓存中保留全量事件树，并派生仅含叶子事件的视图。父事件定义为：其 `event_id` 出现在任一事件的非空 `parent_id` 集合中。对外用于匹配候选与最终落库的事件集合 MUST 为叶子视图。

#### Scenario: Leaves exclude parents with children

- **WHEN** 事件字典中存在事件 A，且至少另一事件的 `parent_id` 等于 A 的 `event_id`
- **THEN** 叶子视图 MUST NOT 包含 A
- **AND** 叶子视图 MUST 包含指向 A 的子事件（若该子事件自身不再是其他事件的父）

#### Scenario: Events without children remain selectable

- **WHEN** 某事件的 `event_id` 不出现在任何非空 `parent_id` 中
- **THEN** 该事件 MUST 出现在叶子视图中并允许作为落库目标

### Requirement: Twenty-four hour dictionary refresh preserves invariants

事件字典 MUST 继续按配置 TTL（默认 24 小时）从兄弟仓刷新。刷新后 MUST 重新派生叶子视图，并按现有增量同步机制更新向量库标准条目，且 MUST 保持「父不可落库、用户表达保留」的不变量。

#### Scenario: TTL expiry refetches and resyncs

- **WHEN** 事件字典缓存已过期
- **AND** 业务路径再次请求事件字典
- **THEN** 系统 SHALL 从兄弟仓重新获取全量事件字典
- **AND** SHALL 派生新的叶子视图
- **AND** SHALL 触发与缓存更新绑定的向量同步逻辑

#### Scenario: Standard sync does not delete user flywheel expressions

- **WHEN** 事件字典刷新触发标准事件同步或父事件移除
- **THEN** 系统 MUST NOT 删除 `source=user` 的用户表达记录
- **AND** MUST NOT 将父事件作为可落库的标准最终事件保留
---
---

### Requirement: Segment pinyin is cut once from the original

段解析 MUST 在任一维转换之前，把该段语音识别原文按字切成带调拼音，并在本次解析内复用。汉字 MUST 对应一个音节。数字、字母和标点 MUST 保留为空位，且空位 MUST NOT 参与词表比对。系统 MUST NOT 因句中夹有数字而放弃整句转换。

#### Scenario: Digits do not block a later event name

- **WHEN** 原文为「120毫升陪方奶」，且「陪方奶」与唯一事件词「配方奶」只差一个声调、声母和韵母相同
- **THEN** 事件视图 MUST 把该片段换成「配方奶」
- **AND** 「120」MUST 仍留在原文位置

### Requirement: Lexicon pinyin is cached outside the request path

非事件规则名词的拼音缓存 MUST 在该模块导入时建成。事件正式名与 `extra_names` 的拼音缓存 MUST 在事件字典载入和手动刷新时建成，并与字典缓存一起替换。转换时 MUST 只读这些缓存，MUST NOT 在请求路径上把词表重新转成拼音。未安装拼音库时，各维视图 MUST 等于原文。

#### Scenario: Dictionary refresh rebuilds the event cache

- **WHEN** 事件字典被手动刷新且词表发生变化
- **THEN** 事件拼音缓存 MUST 按新字典重建
- **AND** 其后的事件视图 MUST 使用新缓存

### Requirement: Rewrite allows one initial and requires a unique hit

转换 MUST 只使用调用方传入的词表。少于两个音节的词 MUST NOT 参加比对。系统 MUST 从左到右替换最长片段。带调拼音完全一致且只对应一个词时 MUST 替换为该词。否则仅当韵母和音节数相同，并且要么恰好一个音节的声母不同、要么恰好一个音节的声调不同，并且这样的词只有一个时，MUST 替换为该词。同一次替换 MUST NOT 既改声母又改声调。零个或多个候选时 MUST 保持该片段原文。声母与声调同时不同的片段 MUST 保持原文。

#### Scenario: One initial difference rewrites the event view

- **WHEN** 原文片段与唯一事件词只差一个声母，韵母和声调相同，且至少两个音节
- **THEN** 事件视图 MUST 使用该事件词

#### Scenario: One tone difference rewrites the event view

- **WHEN** 原文片段与唯一事件词只差一个音节的声调，声母和韵母相同，且至少两个音节
- **THEN** 事件视图 MUST 使用该事件词

#### Scenario: Tone and initial both differ

- **WHEN** 原文片段「是了」，词表中有「吃了」，二者声母和声调都不同
- **THEN** 该片段 MUST 保持「是了」

#### Scenario: Two candidates stay unchanged

- **WHEN** 同一片段在允许的声母差异或声调差异下对应两个词
- **THEN** 系统 MUST NOT 替换该片段

### Requirement: Pinyin rewrite result is logged

各维视图生成后 MUST 打一条 INFO 日志，包含维度名、结果（rewritten、unchanged、no_pinyin、unaligned 或 empty_lexicon）、原文片段和视图片段。改写成功时 `result` MUST 为 `rewritten`。

#### Scenario: A successful rewrite is logged

- **WHEN** 事件视图把原文中的一个片段换成了事件词
- **THEN** 日志 MUST 含 `dim=事件` 且 `result=rewritten`
- **AND** MUST 同时带上替换前片段和替换后片段

### Requirement: Each dimension view is built from the original

操作轨、事件、播报、定位和备注 MUST 各自用本维词表，对原文和只读拼音生成视图。某一维的替换 MUST NOT 写入其它维的视图，也 MUST NOT 改写原文。同一维的全部名词 MUST 在同一次最长匹配中使用。

#### Scenario: Event rewrite does not change the operation view

- **WHEN** 事件视图把「陪方奶」换成「配方奶」，操作轨词表不包含该片段
- **THEN** 操作轨视图 MUST 仍含原文「陪方奶」

#### Scenario: Longer rule noun is kept intact

- **WHEN** 操作轨词表同时含「吃了」和「吃了多少」，原文含「吃了多少」
- **THEN** 操作轨视图 MUST 保留整段「吃了多少」
- **AND** MUST NOT 先把前两字换成单独的「吃了」以致截断后半

### Requirement: Local rules read the dimension view

本维本地规则 MUST 读取本维视图。飞轮、小模型和对外复述 MUST 使用语音识别原文。十分钟对话 MUST 使用语音识别原文。

#### Scenario: Flywheel keeps the heard text

- **WHEN** 事件视图已把同音片段换成事件词，且该维本地规则未命中并继续走飞轮
- **THEN** 飞轮使用的段文本 MUST 仍是替换前的原文

### Requirement: Non-event rule nouns have a single source

操作轨、播报、定位和备注的规则名词 MUST 定义在同一个模块中。事件正式名与 `extra_names` MUST NOT 写入该模块。上述各维的本地匹配正则 MUST 由这些名词元组生成。向该模块增加一个不少于两个音节的名词后，MUST 同时进入该维拼音缓存和该维本地规则。

#### Scenario: A new rule noun participates in rewrite

- **WHEN** 规则名词模块为操作轨新增一个不少于两个音节的名词，且原文中有与它只差一个声母的片段，全表仅此一词
- **THEN** 操作轨视图 MUST 换成该名词
- **AND** 操作轨本地规则 MUST 能按该名词命中

### Requirement: Remark drops the event span by original offsets

备注判断 MUST 按事件维在原文上认定的起止位置删除该片段，MUST NOT 通过读取事件视图整句来删除。备注本维名词的剥离 MUST 使用备注视图。

#### Scenario: Misheard event name is removed by offset

- **WHEN** 事件维认定原文中「陪方奶」对应「配方奶」，备注原文在去掉该起止区间和备注名词后没有剩余明细
- **THEN** 备注 MUST 视为无剩余明细
- **AND** 备注路径 MUST NOT 依赖事件视图里已经写成的「配方奶」才能删掉这一段
---
