# shared-graph

## Purpose

跨业务 LangGraph 共享节点、图状态访问与统一流式编排的行为规格。 Shared gates and typed state used by multiple product modules.

<!-- migrated-from: graph-state-access, langgraph-clinic-graph, langgraph-intent-graph, langgraph-unified-stream, needs-history-gate, shared-graph-nodes, typed-graph-state -->

## Requirements

### Requirement: 整包 State 入参类型为 Any

凡读取 LangGraph 图执行 State 整包的共享公开函数与图节点（含 clinic / tip / care_alert / shared 跨图辅助），其 `state`（或等价整包入参）类型注解 MUST 为 `Any`（或未来等价的结构子类型 Protocol）。MUST NOT 以 `Dict[str, Any]` 作为上述入口的唯一类型注解，以免与 Pydantic State 主路径脱节。

#### Scenario: shared 捷径门禁签名
- **WHEN** 查看 `is_block_fast_path`（或等价 Q&A 捷径强制跳过判定）的函数签名
- **THEN** 其 State 入参注解 SHALL 为 `Any`
- **AND** SHALL NOT 仅为 `Dict[str, Any]`

#### Scenario: clinic Q&A 检索节点签名
- **WHEN** 查看 `search_qa_fast_path`（或等价节点）的函数签名
- **THEN** 其 State 入参注解 SHALL 为 `Any`

### Requirement: 读 State 字段经 state_get

上述入口读取 State 字段时 MUST 使用 `app.shared.graphs.state_patch.state_get`（或同模块对外等价封装）。MUST NOT 假定 State 为 Mapping 而调用 `.get`，MUST NOT 以 `key in state` 作为 Pydantic State 上的主路径存在性判断。

#### Scenario: 强制跳过捷径读标志位
- **WHEN** `is_block_fast_path` 读取 `force_needs_history` / `skip_knowledge` / `block_fast_path` / 问句文本
- **THEN** SHALL 经 `state_get` 取得各字段
- **AND** 传入 Pydantic `ClinicState` 实例时 SHALL 能正确读到属性值（不得因缺少 `.get` 而失败）

#### Scenario: 史接地推导读字段
- **WHEN** `derive_history_grounded`（或等价）由 clinic 终态推导是否史接地
- **THEN** 对 `qa_hit` / `force_needs_history` / `needs_history` 的读取 SHALL 经 `state_get`

#### Scenario: care-alert 月龄预置
- **WHEN** `resolve_baby_age` 判断请求侧预置 `baby_age_months`
- **THEN** SHALL 经 `state_get` 读取该字段（值非 `None` 时作为兜底）
- **AND** MUST NOT 依赖 `"baby_age_months" in state` 作为主路径

### Requirement: 遗留线性步进合并兼容模型 State

若保留 `progressive_thinking`（或等价「线性步骤表 + 就地合并」遗留路径），其对 State 的合并 MUST 使用 `apply_state_patch`（或同等不擦除未提及字段的合并），MUST NOT 假定可对 State 调用 `dict.update`。

#### Scenario: 遗留步进合并补丁
- **WHEN** 遗留线性步进执行某节点并得到字段补丁 dict
- **THEN** 合并进当前 State SHALL 经 `apply_state_patch`（或同等语义）
- **AND** 当 State 为 Pydantic 模型时 SHALL NOT 因调用 `.update` 而失败
---

### Requirement: clinic_graph 状态图结构

系统 SHALL 使用 LangGraph StateGraph 构建诊疗流程图（clinic_graph）。图 MUST NOT 包含 `implicit_feedback`、Q&A 捷径节点（rewrite / search_qa / format_qa）或通识 `search_vectors`。准备与回答链路 SHALL 在无通识检索、无隐式飞轮的前提下完成（可含月龄/画像、按需历史与流式生成等既有非飞轮节点）。

#### Scenario: clinic_graph 不含已删飞轮节点
- **WHEN** 构建 clinic_graph
- **THEN** 图 MUST NOT 注册 `implicit_feedback`、`search_qa_fast_path` 或通识 `search_vectors` 节点

#### Scenario: clinic_graph 仍可流式回答
- **WHEN** 收到合法 clinic 流式请求
- **THEN** 路由仍可经 clinic_graph 产出回答 SSE（无 Q&A 早停、无通识注入）

### Requirement: ClinicState 定义

clinic_graph SHALL 使用独立的 ClinicState 类定义状态字段。

#### Scenario: ClinicState 字段完整性
- **WHEN** 定义 ClinicState
- **THEN** SHALL 包含以下字段：question (str)、device_no (str)、model_config (dict)、data_requirement (dict)、history_events (list)、knowledge (list)、baby_profile (dict)

### Requirement: clinic_graph 与路由集成

路由文件 `routes/clinic.py` SHALL 调用 clinic_graph 执行诊疗流程，替代当前手写逻辑。

#### Scenario: 路由调用 graph
- **WHEN** 接收到 /v1/clinic/stream 请求
- **THEN** 路由 SHALL 构建 ClinicState 输入
- **AND** 调用 clinic_graph.astream() 执行流程
- **AND** 将流式结果转换为 SSE 事件返回

#### Scenario: SSE 事件格式兼容
- **WHEN** clinic_graph 返回流式结果
- **THEN** 转换后的 SSE 事件 SHALL 包含 type（thinking 或 answer）和 content 字段
- **AND** 格式 SHALL 与原有 clinic_stream 接口一致
---
---

### Requirement: intent_graph 状态图结构

系统 SHALL 使用 LangGraph StateGraph 构建意图分析流程图（intent_graph），包含意图缓存匹配、分类前进行中计时探针、意图分类、**分类后备注反查**（仅当存在字典未定名称时由条件边进入）、条件路由、批量历史 CRUD 与查记录模板播报。 图 MUST NOT 在分类前做备注探针或注入备注摘要。 图 MUST NOT 包含 `match_event_by_vector` 节点，MUST NOT 包含 `call_clinic_agent` 节点，MUST NOT 包含 `judge_data_requirement` 或历史答题 LLM 节点，MUST NOT 从 `feeding` 导入 `clinic` 图。 分类后的条件路由（`route_after_classify` 或等价）MUST：当顶层或 `events[]` 存在「`event_name` 非空且 `event_id` 为空」的槽位时，进入备注反查节点； 否则 MUST NOT 进入该节点，并 SHALL.

#### Scenario: intent_graph 节点组成
- **WHEN** 构建 intent_graph
- **THEN** 图 SHALL 包含意图缓存匹配、classify_intent，以及批量执行 CRUD / 拉史模板播报（名称以实现为准）
- **AND** 图 SHALL 在缓存未命中时于分类前注入进行中计时摘要（节点名以实现为准）
- **AND** 图 SHALL 注册分类后备注反查步骤（独立节点或等价），且仅由分类后条件边在存在未定名称时进入
- **AND** 图 SHALL NOT 在分类前注册仅用于备注 OOV 探针的步骤，SHALL NOT 将备注探针摘要写入分类系统提示
- **AND** 图 SHALL 包含条件边，根据缓存命中、未定名称、确认需求与 `op`/`target_type` 路由
- **AND** 图 SHALL NOT 注册 `match_event_by_vector`、`call_clinic_agent` 或历史答题 LLM

#### Scenario: 无未定名称时跳过备注反查节点
- **WHEN** 分类完成且顶层与 `events[]` 均无「有 event_name、无 event_id」的槽位（含闲聊/退出、字典已写满 id）
- **THEN** 图 SHALL NOT 进入备注反查节点
- **AND** SHALL 按确认需求与 `op`/`target_type` 直接路由到 END、模板查记录或批量 CRUD（与反查完成后相同规则）

#### Scenario: 有未定名称时进入备注反查
- **WHEN** 分类完成且存在「有 event_name、无 event_id」的槽位
- **THEN** 图 SHALL 进入备注反查节点再按确认/op 继续路由

#### Scenario: feeding 意图执行落库
- **WHEN** 分类或缓存结果为 create/update/delete 且无需确认
- **THEN** 图 SHALL 在 Python 侧执行 history HTTP 后结束
- **AND** SHALL NOT 把未执行结构交给 Go 写库

#### Scenario: history 意图路由
- **WHEN** 分类结果为查记录（`op=read` 或 `target_type=history`）
- **THEN** 图 SHALL 按已定事件拉史并用模板填写 `content` 后结束
- **AND** SHALL NOT 进入 clinic_graph
- **AND** SHALL NOT 调用历史答题 LLM

#### Scenario: conversation 意图路由
- **WHEN** classify_intent 返回 target_type=conversation
- **THEN** 图 SHALL 结束并带短回复 `content`
- **AND** SHALL NOT 调用 clinic agent

#### Scenario: exit 意图路由
- **WHEN** classify_intent 返回 target_type=exit
- **THEN** 图 SHALL 直接返回 IntentResponse，不执行落库

#### Scenario: 不再路由 suggest
- **WHEN** 用户输入成长建议类闲聊
- **THEN** 意图图 MAY 将其归为 conversation
- **AND** SHALL NOT 再进入 suggest + clinic 分支

### Requirement: IntentState 定义

intent_graph SHALL 使用独立的 IntentState 类定义状态字段。

#### Scenario: IntentState 字段完整性
- **WHEN** 定义 IntentState
- **THEN** SHALL 包含以下字段：user_input (str)、device_no (str)、model_config (dict)、event_dictionary (list)、intent_result (dict)、data_requirement (dict)、history_events (list)、knowledge (list)、baby_profile (dict)、response (str)

### Requirement: intent_graph 与路由集成

路由文件 `routes/intent.py` 的非流式与流式入口 SHALL 调用同一 `intent_graph` 执行意图分析。

#### Scenario: 非流式路由调用 graph
- **WHEN** 接收到 `/v1/analyze/intent` 请求
- **THEN** 路由 SHALL 构建 IntentState 输入
- **AND** 调用 intent_graph（ainvoke 或等价）执行流程
- **AND** 从最终状态提取 IntentResponse 返回
- **AND** SHALL NOT 调用 call_clinic_agent

#### Scenario: 流式路由调用同一 graph
- **WHEN** 接收到 `/v1/analyze/intent/stream` 请求
- **THEN** 路由 SHALL 对同一 intent_graph 做流式执行
- **AND** 最终 answer 语义与非流式一致

### Requirement: intent_graph 兼容性

intent_graph 的返回结果 SHALL 与当前 analyze_intent 接口的返回格式完全兼容。

#### Scenario: 返回格式兼容
- **WHEN** intent_graph 执行完成
- **THEN** 返回的 IntentResponse SHALL 包含 target_type、action、event_name、keywords、content 字段
- **AND** 字段类型和语义 SHALL 与原有接口一致
---

### Requirement: 分类提示注入全量树且 read 可输出父 id

`classify_intent` 的系统提示 SHALL 注入全量事件树（含父），并标明每项为父或叶子及从属关系。create/update/delete MUST 只使用叶子 id。read 当用户说的是父名时 MUST 输出该父 id，MUST NOT 由模型自行展开为多个叶子 id。执行查记录时再递归展开叶子。

#### Scenario: Prompt lists parent names
- **WHEN** 构建意图分类系统提示且字典中存在父事件「换尿布」及其叶子
- **THEN** 提示中 SHALL 出现换尿布为父及叶子名称
- **AND** SHALL 仍列出叶子供记事件匹配

#### Scenario: Read of parent outputs parent id
- **WHEN** 用户问「上一次换尿布是什么时候」且分类成功
- **THEN** 分类结果的 `event_id` 或 `event_ids` SHALL 含换尿布的父 id
- **AND** SHALL NOT 仅输出尿尿或拉屎之一而不含父 id

### Requirement: 分类须拆分复合切换句且每件自带动作

当分类成功且用户一句话同时要停止一件已有叶子并开始/记录另一件时，结果 MUST 输出 `events[]` 至少两项，每项 MUST 自带 `action` 与字典叶子 id/名。停止项 MUST 为 `action=end`；另一项 MUST 为 `start` 或 `one`。系统 MUST NOT 把停止与开始揉成同一子项。顶层 `action` SHALL 为 `multi`。分类系统提示 MUST 用 `events[]` 的字段含义表达「一句话多件、每件自己的 action」，MUST NOT 罗列用户句式模板（如「不 X 了改 Y」）。缓存未命中时，分类前提示 MUST 注入本设备进行中计时摘要（见进行中探针要求）。

#### Scenario: 不爬了改坐了拆成 end 与 start
- **WHEN** 字典含叶子「爬练习」「坐练习」，用户输入「现在不爬了，改坐了」且分类成功
- **THEN** `events[]` SHALL 含一项 `action=end` 且事件为爬练习
- **AND** SHALL 含另一项 `action=start` 或 `action=one` 且事件为坐练习
- **AND** SHALL NOT 仅输出一件或两件均为 `one`/`start`

#### Scenario: 分类注入进行中摘要
- **WHEN** 构建设备已有「爬练习」进行中计时记录且缓存未命中时的分类系统提示
- **THEN** 提示 SHALL 出现爬练习为进行中及该叶子字典 id
- **AND** SHALL NOT 包含该条记录的 history id

### Requirement: 分类提示叶子可带字典类型且不得采信模型返回的类型

分类提示中的叶子条目 MAY 带字典 `type`（`one|time|number`），仅供模型选择 `start`/`end`/`one`。系统 MUST NOT 把 LLM 返回的 `event_type` 作为落库或计时判定依据。计时与否 MUST 在后续组装 batch 时按事件字典该叶子的 `event_type` 决定。

#### Scenario: 提示可含 type 但不采用模型类型
- **WHEN** 字典中爬练习 `event_type=time`、某一次性事件 `event_type=one`
- **THEN** 分类提示 MAY 在对应叶子上标明 type
- **AND** 即使模型 JSON 含 `event_type`，后续落库 MUST 仍以字典为准

### Requirement: 分类提示仅描述字段含义与表约束

`classify_intent` 的系统提示 SHALL 说明各 JSON 字段含义（`op`/`action`/`events`/`event_ids`/`start_time`/`end_time`/`remark_keyword`/`missing_events` 等）以及事件表约束。`op` 的说明 MUST 按语义区分 create / read / update / delete，MUST NOT 用用户口头关键字或例句把某类话术绑定到某个 `op`（包括不得写「上次/上一次/什么时候」即 read）。系统 MUST NOT 在提示中维护同音对照表或句式清单。系统提示 MUST 说明：表内已有活动的简称或进行状态须对到表内真名与 id；表中不存在的专名/代号不得凭常识改写成某类别事件，应保留用户词且 `event_id` 为空。系统提示 MUST NOT 注入备注探针摘要。

#### Scenario: 提示不含上一次即查询
- **WHEN** 构建分类系统提示
- **THEN** 提示 SHALL 包含 `op=read` 与 `op=delete` 的字段含义
- **AND** SHALL NOT 出现将「上一次」或「什么时候」指定为 read 的规则句

#### Scenario: 删除上一次由字段含义区分
- **WHEN** 用户输入「删除上一次坐练习的记录」且分类成功、字典含坐练习
- **THEN** 结果 `op` SHALL 为 `delete`
- **AND** SHALL NOT 为 `read`

#### Scenario: 提示区分简称与专名升格
- **WHEN** 构建分类系统提示
- **THEN** 提示 SHALL 要求将表内活动的进行态/简称对到表内真名（例如正在爬对应爬练习）
- **AND** SHALL 禁止将表外专名凭常识改写成类别事件
- **AND** SHALL NOT 包含「备注探针摘要」类注入块

### Requirement: 分类前注入进行中计时摘要

当意图缓存未命中时，系统 SHALL 在分类前拉取近窗历史，筛出 `endTime` 为空或 0 且字典 `event_type` 为 `time` 的叶子，将名称、字典 id 与开始时间作为一行摘要注入分类提示。无此类记录时 MUST 明确写无进行中计时。摘要 MUST NOT 包含历史行 id。`action=end` 的 batch 项仍 MUST 只带叶子 `eventId`，MUST NOT 因探针填写 `history_id`。本要求 MUST NOT 被解释为允许分类前备注探针。

#### Scenario: 有进行中则写入提示
- **WHEN** 缓存未命中且近窗存在爬练习进行中（计时、无结束时间）
- **THEN** 分类提示 SHALL 含爬练习及其字典 id
- **AND** SHALL NOT 含该历史行主键

#### Scenario: 无进行中也说明
- **WHEN** 缓存未命中且近窗无进行中计时
- **THEN** 分类提示 SHALL 表明当前无进行中计时

#### Scenario: 分类提示无备注探针摘要
- **WHEN** 缓存未命中且用户输入含字典外专名
- **THEN** 分类系统提示 SHALL NOT 包含「备注探针摘要」或等价备注命中聚合旁白

### Requirement: 意图分类 LLM 失败用户文案

当意图分类调用 LLM 失败（含缺 model、上游错误）时，系统 MUST NOT 假装完成有效 CRUD/查记录意图。系统 SHALL 向用户反馈固定文案「脑电波过载，请稍后重试」（可通过 `intent_result.content` 与/或流式 `thinking` 事件）。系统 MUST NOT 为该失败自动切换其它 LLM 模型后再继续分类。

#### Scenario: 分类失败软回执
- **WHEN** `classify_intent` 因 LLM 调用失败进入错误处理
- **THEN** 返回结果中用户可见文案 SHALL 为「脑电波过载，请稍后重试」
- **AND** SHALL NOT 继续尝试保底列表中的其它模型

#### Scenario: 流式分类失败可推 thinking
- **WHEN** 意图流式请求中分类 LLM 失败且存在 custom thinking 消费者
- **THEN** 系统 MAY 再推送一条内容为「脑电波过载，请稍后重试」的 thinking
- **AND** 最终 answer 中的用户可见说明 SHALL 含同一文案（或等价唯一告知）

### Requirement: 意图图按子项 op 与 target_type 路由

意图图在意图就绪且无需继续备注反查后，SHALL 按下列规则路由：若 `need_confirm` 则结束等待确认；若存在子项 `op=read` 或 `target_type=history` 则进入模板查记录；若存在子项 `op` 属于 `create|update|delete|end` 则进入批量落库；若 `target_type` 为 `conversation` 或 `exit` 则结束。路由 MUST NOT 读取顶层 `op` 或顶层 `action`。

#### Scenario: 已确认复合 CUD
- **WHEN** `need_confirm` 为假且 `events` 含 `end` 与 `create`
- **THEN** 图 SHALL 进入批量落库节点

#### Scenario: 查记录
- **WHEN** `events` 含 `op=read`（或 `target_type=history`）且不需确认或已确认
- **THEN** 图 SHALL 进入查记录播报节点

#### Scenario: 闲聊
- **WHEN** `target_type` 为 `conversation` 且无 CUD/read 子项
- **THEN** 图 SHALL 结束且不进入批量落库

### Requirement: 意图缓存载荷以 events 为准

意图缓存写入与命中复用时，载荷 MUST 包含 `events`（每项含 `op`），MUST NOT 依赖顶层 `op` 作为唯一操作权威。旧缓存若仅有顶层 `op` 而无可用 `events`，系统 MUST 视为不可复用或先投影为 `events` 后再用。

#### Scenario: 缓存命中复合意图
- **WHEN** 缓存载荷含带 `op` 的 `events` 且相似度达标
- **THEN** 系统 SHALL 能按子项 `op` 路由执行或确认
- **AND** MUST NOT 因缺少顶层 `op` 而拒绝命中

### Requirement: 缓存命中后经槽位覆盖再路由

意图分析图在 `match_intent_cache` 高置信命中后，SHALL 先执行槽位覆盖节点（如 `overlay_slots`），再进入既有读历史 / 落库 / 结束路由。当槽位覆盖判定须降级分类时，图 SHALL 视为缓存未命中并进入 `in_progress_probe` → `classify_intent`（或等价）链路，MUST NOT 带着未覆盖的单条缓存结果免确认落库。

#### Scenario: 命中后先覆盖
- **WHEN** `match_intent_cache` 返回命中且无需因多钟点降级
- **THEN** 图 SHALL 在执行 CRUD 或 speak 之前完成 clock/qty 覆盖

#### Scenario: 降级后进分类
- **WHEN** 槽位覆盖判定多钟点对单条 events
- **THEN** 图 SHALL 进入分类路径
- **AND** `need_confirm` 行为 SHALL 遵循分类路径默认确认规则

### Requirement: 意图主图以分句多维替代整包缓存与满血分类

意图分析主路径 SHALL 以「单事件多维 / 复合分句 + 段多维拼装」为编排核心，随后进入既有确认、批量落库或模板查史。系统 MUST NOT 再以「整句意图缓存命中 → overlay_slots → 免确认执行」作为默认热路径，MUST NOT 再以满血一次多 events 分类节点作为默认冷路径。

#### Scenario: 单事件不经整包缓存免确认
- **WHEN** 用户输入单事件短句且事件短说法库命中
- **THEN** 系统 SHALL 经段多维得到事件身份并进入确认或既定执行策略
- **AND** SHALL NOT 直接回放历史整包 multi-events 且 `need_confirm=false` 落库

#### Scenario: 复合句经分句节点
- **WHEN** 用户输入复合句
- **THEN** 图或等价管线 SHALL 包含分句步骤与段循环多维步骤
- **AND** SHALL NOT 跳过段循环而一次产出未经拼装校验的满血 events

### Requirement: 拼装后复用执行与查史节点

段多维拼装得到的 `events[]`（及 target_type / history_mode）SHALL 继续由既有 `execute_history_crud` / `speak_history`（或等价）执行；查史与 CRUD 的 HTTP 边界不变。

#### Scenario: 拼装后 create 走批量落库
- **WHEN** 拼装结果为 feeding create 叶子且已通过确认策略
- **THEN** 系统 SHALL 走批量历史写入路径并模板回执
---

### Requirement: Single LangGraph orchestration for stream and non-stream

clinic、tip 与 intent 的数据准备（及 intent 冷启动图路径）SHALL 由同一已编译 LangGraph 图执行；流式与非流式 SHALL NOT 维护第二份平行的节点执行边表作为主路径。

#### Scenario: Clinic stream uses clinic_graph

- **WHEN** 客户端调用 `/v1/clinic/stream` 并进入数据准备
- **THEN** 系统 SHALL 通过 `clinic_graph` 的流式执行推进准备节点（含 needs_history 条件边）
- **AND** SHALL NOT 再以路由内手写 prepare_steps 列表作为准备编排主路径

#### Scenario: Non-stream intent still ainvoke

- **WHEN** 客户端调用非流式 intent 分析
- **THEN** 系统 SHALL 继续（或等价）使用 `intent_graph.ainvoke`，与流式共享同一图定义

#### Scenario: Tip stream uses tip_graph

- **WHEN** 客户端调用 `/v1/tip/stream` 并进入数据准备
- **THEN** 系统 SHALL 通过 `tip_graph`（或明确的同一图入口）执行准备，而非独立于图的步骤表主路径

### Requirement: Progressive thinking via graph custom stream

流式路径 SHALL 在每个将执行的编排节点之业务逻辑开始前，经 LangGraph custom 流（或等价节点内 stream writer）发出对应 thinking；SHALL NOT 仅依赖 `stream_mode=updates` 的节点完成事件作为该步 thinking 的触发。

#### Scenario: Thinking before slow node work

- **WHEN** 流式执行到达需调用 LLM 或外部 HTTP 的准备节点
- **THEN** 客户端 SHALL 在该节点业务 await 完成之前收到该节点 thinking SSE

#### Scenario: Thinking copy mapped by node name

- **WHEN** 图执行节点 `judge_needs_history`（或其它已映射节点）
- **THEN** thinking 内容 SHALL 来自既有节点名→文案映射（或与其等价的统一文案源）

#### Scenario: Ainvoke ignores custom

- **WHEN** 非流式路径 `ainvoke` 同一节点
- **THEN** 系统 SHALL 正常完成状态更新，且不要求产生 SSE thinking

### Requirement: SSE contract preserved

本能力 SHALL NOT 改变既有 SSE 事件类型约定（如 thinking / answer / done，以及 intent answer 的 JSON 包装方式）。

#### Scenario: Clinic thinking and answer types

- **WHEN** `/v1/clinic/stream` 运行
- **THEN** 逐步进度仍以 `type=thinking` 推送，回答仍以 `type=answer`（及既有 done）推送

### Requirement: Nested clinic progress visible on intent stream

当 intent 流式路径进入需执行 clinic 数据准备的分支时，系统 SHALL 使 clinic 准备阶段的逐步 thinking 对客户端可见（通过内层 astream 转发 custom，或等价的可观测流边界）。

#### Scenario: History or conversation via call_clinic_agent

- **WHEN** intent 冷启动流式路由至 clinic agent 且执行 clinic 准备节点
- **THEN** 客户端 SHALL 能收到准备阶段的逐步 thinking，而非仅在 clinic 整段 `ainvoke` 结束后才出现进度

### Requirement: Answer token streaming remains after orchestration

最终口语/回答的 token 级流式输出 SHALL 可在图编排完成（或到达生成边界）之后进行；本要求 SHALL NOT 强制将 token 生成实现为仅返回 dict 的图节点。

#### Scenario: Clinic answer after prepare graph

- **WHEN** clinic 准备图执行结束
- **THEN** 系统 MAY 继续使用既有 `stream_response`（或等价）推送 answer chunks，且准备阶段 thinking 已按节点发出

### Requirement: Needs-history gate stays graph-owned

喂养历史门禁与范围拉取的条件跳过语义 SHALL 仅由 `clinic_graph`（及共享节点）表达；流式路径 SHALL NOT 再复制一套独立的 needs_history 步进条件作为编排真相。

#### Scenario: Gate false skips fetch in stream

- **WHEN** `needs_history` 为 false 且未 force，且走 clinic 流式
- **THEN** 图 SHALL 跳过范围判断与 fetch_history（与非流式 ainvoke 相同）
- **AND** 客户端 SHALL NOT 收到仅属于已跳过 `fetch_history` 节点的 thinking
---

### Requirement: No tip stream in unified stream docs

统一流式编排约定 MUST NOT 再要求实现或保留 `tip_graph` / `/v1/tip/stream` 作为存活能力。clinic、intent、care-alert、growth-trajectory 等存活流式入口仍须遵守 custom thinking + 对外 LLM stream 约定。

#### Scenario: Tip graph not required

- **WHEN** 对照统一流式能力要求
- **THEN** MUST NOT 将 tip_graph 列为必须部署的图入口
---

### Requirement: Judge needs history before scope and fetch

系统在判定喂养历史的事件类型与时间范围之前，SHALL 先执行独立节点判断是否需要根据喂养历史回答；SHALL NOT 将 `needs_history` 并入 `data_requirement` 的职责。

#### Scenario: Clinic open chat runs gate first

- **WHEN** `/v1/clinic/stream` 或 intent 的 conversation/suggest 路径进入 clinic 数据准备
- **THEN** 系统 SHALL 先运行 `judge_needs_history`，再根据结果决定是否运行 `judge_data_requirement` 与 `fetch_history`

#### Scenario: Scope node remains scope-only

- **WHEN** `needs_history` 为 true 且执行 `judge_data_requirement`
- **THEN** 该节点 SHALL 仅产出 event_ids / time_range / limit（及既有自定义时间字段），SHALL NOT 负责是否需要历史的布尔判定

### Requirement: Loose gate with fail-open default

`judge_needs_history` SHALL 采用宽松策略：若喂养历史可能有助于回答则判定为需要；LLM 调用失败、解析失败或缺少明确布尔时 SHALL 默认 `needs_history=true`。

#### Scenario: Ambiguous feeding-related advice

- **WHEN** 用户问题与宝宝近期喂养/睡眠等模式相关，即使未明确「查记录」
- **THEN** 门禁 SHALL 倾向 `needs_history=true`

#### Scenario: Pure chit-chat or generic knowledge

- **WHEN** 用户问题为纯闲聊或与该宝宝近期记录无关的通用知识
- **THEN** 门禁 MAY 判定 `needs_history=false`

#### Scenario: LLM or parse failure

- **WHEN** 门禁 LLM 失败或无法解析出合法布尔
- **THEN** 系统 SHALL 将 `needs_history` 设为 true

### Requirement: Skip scope and fetch when history not needed

当 `needs_history` 为 false 且未被上游强制时，系统 SHALL 跳过 `judge_data_requirement` 与 `fetch_history`，并将 `history_events` 置为空列表；SHALL NOT 因此跳过 `search_vectors` 或 `fetch_baby_profile`（除非既有其它旗标如 `skip_knowledge` 另有规定）。

#### Scenario: Gate says false

- **WHEN** `needs_history` 为 false 且 `force_needs_history` 不为 true
- **THEN** 系统 SHALL 不调用范围判断 LLM，SHALL 不请求喂养历史 HTTP API，且 `history_events` SHALL 为空列表
- **AND** 数据准备 SHALL 继续执行知识检索与宝宝画像（在适用路径上）

#### Scenario: Thinking copy matches executed nodes

- **WHEN** `needs_history` 为 false 从而跳过拉取
- **THEN** 流式 thinking SHALL NOT 展示「正在拉取/翻看喂养记录」类仅属于 `fetch_history` 的文案

### Requirement: Upstream force needs history

intent 的 `target_type=history` 与 tip 主路径 SHALL 强制需要喂养历史：SHALL 跳过 `judge_needs_history`，或设置 `force_needs_history=true` 使得范围判断与拉取仍执行。

#### Scenario: Intent history path

- **WHEN** `call_clinic_agent` 处理 `target_type=history`
- **THEN** 系统 SHALL 不因门禁而跳过历史拉取，SHALL 仍按既有逻辑拉取喂养历史（并可继续 `skip_knowledge`）

#### Scenario: Tip stream path

- **WHEN** tip 流式数据准备运行
- **THEN** 系统 SHALL 不运行 `judge_needs_history`，SHALL 继续使用既有硬编码或等价的 `data_requirement` 拉取历史

### Requirement: Gate only affects feeding history

本能力 SHALL 仅门禁喂养历史数据准备；SHALL NOT 改变知识向量检索或宝宝画像的触发条件（`skip_knowledge` 等既有行为除外）。

#### Scenario: Vectors and profile unchanged by gate false

- **WHEN** clinic 续聊路径上 `needs_history` 为 false
- **THEN** 系统 SHALL 仍可执行 `search_vectors` 与 `fetch_baby_profile`（除非该路径另有跳过规则）
---

### Requirement: Gate result selects clinic grounding prompt mode

当 clinic（含 intent 共用的 clinic_answer 路径）生成面向用户的回答时，系统 SHALL 根据本轮 `needs_history`（及 `force_needs_history`）选择提示词接地模式：

- `needs_history=true`（或强制需要史）：SHALL 使用要求点名喂养记录依据的提示约束（有记录注入时必须点名）；若注入陪伴对话，SHALL 要求点名对话依据。
- `needs_history=false` 且未强制：SHALL NOT 在系统提示或收尾指令中要求点名喂养记录；SHALL NOT 要求点名近期陪伴对话（口径 B）；SHALL NOT 注入喂养记录明细块；SHALL NOT 注入 `chat_context` 文本块作为「上次你说」类依据；SHALL 在收尾引导家长口语确认是否认这段回应（便于隐式采纳）。

tip 主路径不受本需求改变（仍按 tip 既有有据点名规则）。

#### Scenario: History needed keeps citation rules
- **WHEN** `needs_history` 为 true 且已注入喂养记录
- **THEN** clinic 生成提示词 SHALL 要求点名至少 1 条相关喂养事实

#### Scenario: History not needed drops history and chat citation
- **WHEN** `needs_history` 为 false 且 `force_needs_history` 不为 true
- **THEN** clinic 生成提示词 SHALL NOT 包含「必须点名喂养记录」或「必须点名近期陪伴对话」类硬约束
- **AND** 用户消息 SHALL NOT 包含喂养记录明细块与 `chat_context` 依据块
- **AND** 收尾 SHALL 要求轻轻征求家长对这段回应的肯定/否定
---

### Requirement: 节点文件组织

所有 LangGraph 节点 SHALL 遵循一节点一文件原则，存放在 `app/graphs/nodes/` 目录。

#### Scenario: 节点文件结构
- **WHEN** 查看 `app/graphs/nodes/` 目录
- **THEN** SHALL 包含以下文件：classify_intent.py、judge_data_requirement.py、fetch_history.py、search_vectors.py、fetch_baby_profile.py、generate_response.py、stream_response.py
- **AND** 每个文件 SHALL 只包含一个节点函数及其辅助逻辑

### Requirement: 节点纯函数设计

每个节点 SHALL 为纯函数，输入 State，返回 State 的部分更新字典。

#### Scenario: 节点输入输出规范
- **WHEN** 实现一个节点函数
- **THEN** 函数 SHALL 接收 State 对象作为参数
- **AND** 函数 SHALL 返回 dict，包含需要更新的 State 字段
- **AND** 函数 SHALL 不直接修改输入的 State 对象

### Requirement: fetch_history 节点

fetch_history 节点 SHALL 根据 data_requirement 判断是否使用 filter API。

#### Scenario: 有数据需求判断结果时使用 filter API
- **WHEN** state.data_requirement 包含 event_ids 或 time_range
- **THEN** 节点 SHALL 调用 `http_client.get_filtered_history_events` 方法
- **AND** 传入 event_ids、start_time、end_time、limit 参数

#### Scenario: 无数据需求判断结果时使用全量 API
- **WHEN** state.data_requirement 为空或 None
- **THEN** 节点 SHALL 调用 `http_client.get_history_events` 方法
- **AND** 仅传入 device_no 参数

#### Scenario: filter API 不可用时降级
- **WHEN** 调用 `get_filtered_history_events` 返回 HTTP 错误
- **THEN** 节点 SHALL 降级调用 `get_history_events` 拉取全量数据
- **AND** 记录降级日志

### Requirement: judge_data_requirement 节点

judge_data_requirement 节点 SHALL 调用 LLM 判断需要拉取的历史数据范围。

#### Scenario: LLM 正常返回
- **WHEN** LLM 返回合法的 JSON（包含 event_ids 和 time_range）
- **THEN** 节点 SHALL 将结果存入 state.data_requirement
- **AND** 验证 event_ids 中的 ID 在事件字典中存在

#### Scenario: LLM 返回格式错误
- **WHEN** LLM 返回的 JSON 格式无效
- **THEN** 节点 SHALL 使用默认配置：event_ids 为空、time_range 为 "last_7_days"
- **AND** 记录警告日志

#### Scenario: LLM 返回未知时间范围
- **WHEN** LLM 返回的 time_range 不在可选值列表中
- **THEN** 节点 SHALL 使用默认时间范围：last_7_days

#### Scenario: LLM 返回不存在的事件ID
- **WHEN** LLM 返回的 event_ids 不在事件字典中
- **THEN** 节点 SHALL 忽略该事件ID，保留有效的事件ID
- **AND** 如果所有事件ID都无效，使用空列表

### Requirement: fetch_baby_profile 节点

fetch_baby_profile 节点 SHALL 调用 Go 侧 API 获取宝宝画像。

#### Scenario: 正常获取宝宝画像
- **WHEN** fetch_baby_profile 节点执行
- **THEN** 节点 SHALL 调用 `http_client.get_baby_profile` 方法
- **AND** 将结果存入 state.baby_profile

#### Scenario: 宝宝画像不存在
- **WHEN** get_baby_profile 返回 None
- **THEN** 节点 SHALL 将 state.baby_profile 设为空字典
- **AND** 不中断流程

### Requirement: generate_response 节点

generate_response 节点 SHALL 根据意图类型和历史数据，调用 LLM 生成回答。

#### Scenario: history 意图生成回答
- **WHEN** state.intent_result.target_type 为 history
- **THEN** 节点 SHALL 使用 history_answer 提示词
- **AND** 将历史记录作为上下文传入 LLM
- **AND** 将 LLM 回答存入 state.response

#### Scenario: suggest 意图生成建议
- **WHEN** state.intent_result.target_type 为 suggest
- **THEN** 节点 SHALL 使用 suggest_answer 提示词
- **AND** 将历史记录、向量检索结果、宝宝画像作为上下文传入 LLM
- **AND** 将 LLM 回答存入 state.response

### Requirement: stream_response 节点

stream_response 节点 SHALL 流式调用 LLM，返回诊疗回答。

#### Scenario: 流式生成诊疗回答
- **WHEN** stream_response 节点执行
- **THEN** 节点 SHALL 使用 clinic_answer 提示词
- **AND** 将历史记录、向量检索结果、宝宝画像作为上下文
- **AND** 流式调用 LLM，yield 每个 chunk
- **AND** 支持 thinking 模式（分离思考和回答内容）

### Requirement: classify_intent 节点

classify_intent 节点 SHALL 调用 LLM 进行意图分类。

#### Scenario: 意图分类流程
- **WHEN** classify_intent 节点执行
- **THEN** 节点 SHALL 获取事件字典
- **AND** 使用 intent_classification 提示词
- **AND** 调用 LLM 进行意图分类
- **AND** 解析 LLM 返回的 JSON，存入 state.intent_result

#### Scenario: 喂养场景事件名匹配
- **WHEN** classify_intent 返回 target_type=feeding 且 event_name 为空
- **THEN** 节点 SHALL 根据用户文本匹配事件字典中的关键词
- **AND** 填充 event_name 字段

#### Scenario: 对话场景兜底文案
- **WHEN** classify_intent 返回 target_type=conversation 且 content 为空
- **THEN** 节点 SHALL 使用预设的兜底文案填充 content 字段
---

### Requirement: Clinic and tip MUST NOT inject general knowledge retrieval

clinic 与 tip 图路径 MUST NOT 调用通识向量检索（原 `search_vectors` / `mother_baby_knowledge`）并向回答 prompt 注入「知识库参考」类摘录。共享节点目录中若仍保留 `search_vectors` 实现，MUST NOT 被 clinic/tip 图挂载。

#### Scenario: Tip graph has no search_vectors edge

- **WHEN** 构建 tip_graph
- **THEN** 节点序列 MUST NOT 包含通向通识检索的边

#### Scenario: Clinic graph has no knowledge injection node

- **WHEN** 构建 clinic_graph
- **THEN** 执行路径 MUST NOT 进入通识 `search_vectors` 节点
---

### Requirement: 四图 State 须为 Pydantic 模型

`intent_graph`、`clinic_graph`、`tip_graph`、`care_alert_graph`（或等价 care-alert 编排入口）的 State 类型 MUST 为 Pydantic `BaseModel`（允许各模块命名为 `IntentState`/`ClinicState`/`TipState`/`CareAlertState`）。系统 MUST NOT 以未建模的匿名 `dict` 作为上述图的主路径初始 State 构造方式。路由或 analyze 服务构造初始 State 时 SHALL 使用模型构造函数（关键字参数赋值）。

#### Scenario: intent 冷启动构造
- **WHEN** `/v1/analyze/intent` 冷启动进入 `intent_graph`
- **THEN** 初始 State SHALL 为 Pydantic 意图 State 实例（或经单一边界序列化，但源构造 MUST 为模型）
- **AND** SHALL 通过字段赋值提供 `user_input`、`device_no`、事件字典与 `conversation_id`（若适用）

#### Scenario: clinic/tip/care-alert 入口同类
- **WHEN** clinic、tip 或 care-alert 分析进入对应图
- **THEN** 初始 State SHALL 同样以该图 Pydantic State 构造
- **AND** MUST NOT 以散落字符串 key 的匿名 dict 字面量作为唯一构造源

### Requirement: 节点读写与补丁合并

图节点 SHALL 以对应 Pydantic State（或共享 Protocol）读取字段属性。节点写回 SHALL 返回字段补丁；编排层 MUST 将补丁合并进 State，且 MUST NOT 因合并实现丢弃 State 上已存在、补丁未提及的已注入字段（例如 `event_dictionary`）。

#### Scenario: 补丁不擦除事件字典
- **WHEN** 初始 State 含非空 `event_dictionary`，随后某节点仅返回其它字段补丁
- **THEN** 合并后的 State.`event_dictionary` SHALL 仍为非空

#### Scenario: 属性读取
- **WHEN** `classify_intent`（或等价意图分类节点）执行
- **THEN** SHALL 从 State 属性读取 `user_input` 与 `model_config`（不得仅依赖已删除的并行 dict 钥匙作为主路径）

### Requirement: 共享节点以 Protocol 声明依赖字段

`app/shared/graphs` 下跨 clinic/tip/care-alert（及 intent 若复用）的节点 MUST 以 typing `Protocol`（或等价结构子类型）声明所需字段，MUST NOT 硬编码依赖某一业务模块的完整 State 类以致 feeding↔clinic 互引。

#### Scenario: fetch_history 不导入 clinic State
- **WHEN** 实现或调用共享 `fetch_history`
- **THEN** 其类型注解 SHALL 不要求导入 `ClinicState` 作为唯一合法输入类型
- **AND** 具备 `device_no` 与数据需求字段的 tip/care-alert State 仍可调用

### Requirement: IntentResult 与 DataRequirement 模型化

意图图主路径中的意图结果 MUST 使用 Pydantic `IntentResult`（名称以实现为准）承载，MUST NOT 以无模式的 `Dict[str, Any]` 作为分类/备注反查/确认管线的主存储类型。clinic/tip/care-alert 用于驱动拉史的数据需求 MUST 使用 Pydantic `DataRequirement`（名称以实现为准）。care-alert 的 `items` SHALL 使用既有条目 DTO 类型列表。

#### Scenario: 分类产出 IntentResult
- **WHEN** `classify_intent` 成功解析 LLM JSON
- **THEN** 写入 State 的意图结果 SHALL 为 `IntentResult` 实例（或等价模型）
- **AND** 后续备注反查与确认管线 SHALL 能按字段读写 `op`、`event_id`、`remark_keyword` 等

#### Scenario: judge 产出 DataRequirement
- **WHEN** `judge_data_requirement` 完成
- **THEN** State 上的数据需求 SHALL 为 `DataRequirement` 实例
- **AND** `fetch_history` SHALL 从该模型字段读取筛选条件

### Requirement: 流式终态合并保持模型语义

经 `astream`/`iter_graph_custom_thinking`（或等价）合并 updates 得到的终态 MUST 保持与非流式 `ainvoke` 相同的 Pydantic State 字段语义，MUST NOT 因 dict 合并丢失已声明通道。

#### Scenario: intent 流式与非流式字段一致
- **WHEN** 同一冷启动输入分别走非流式 `ainvoke` 与流式 thinking 消费
- **THEN** 终态中的 `user_input`、事件字典与意图结果关键字段语义 SHALL 一致（允许实例 vs dump 的表示差，语义 MUST 等价）
---
