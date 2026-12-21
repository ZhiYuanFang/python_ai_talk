# companion

## Purpose

陪伴/闺蜜人设、会话预算、桥接意图与家长称呼提示的行为规格。 Companion dialogue hooks grounded in baby profile context.

<!-- migrated-from: baby-age-months-context, baby-profile-prompt-fields, bestie-companion-persona, bestie-dialogue-hooks, companion-context-budget, companion-session, grounded-bestie-prompts, intent-companion-bridge, parent-addressee-prompts, parenting-expert-prompts -->

## Requirements

### Requirement: Shared birthday-to-months derivation

The system SHALL provide a shared helper to derive non-negative baby age in whole months from birthday using Asia/Shanghai calendar rules (same semantics as tip `derive_baby_age`). Tip and clinic SHALL use this shared derivation. Missing or unparsable birthday SHALL yield unknown age (not zero).

#### Scenario: Valid birthday yields months
- **WHEN** baby profile contains a valid birthday
- **THEN** clinic and tip compute the same integer months value for the same calendar day

#### Scenario: Missing birthday is unknown
- **WHEN** birthday is absent or unparsable
- **THEN** age months remain unset/unknown and MUST NOT be coerced to 0

### Requirement: Age band for Q&A matching

The system SHALL map months to age_band as: months < 36 → `m{N}`; months >= 36 → `y{Y}` where Y is floor(months/12). Q&A ingest and search SHALL use this band.

#### Scenario: Under three years uses month band
- **WHEN** baby age is 11 months
- **THEN** age_band is `m11`

#### Scenario: Three years and above uses year band
- **WHEN** baby age is 40 months
- **THEN** age_band is `y3`

### Requirement: Clinic prompts use months not raw birthday

Clinic answer prompts SHALL inject derived baby age months (or an explicit unknown label) instead of raw birthday fields when presenting age context to the model.

#### Scenario: Prompt shows months
- **WHEN** clinic builds the answer prompt and months are known
- **THEN** the prompt includes age in months rather than the raw birthday timestamp/string alone
---
---

### Requirement: 画像提示对齐生日接口字段

诊疗回答与覆盖缺口软回复在向模型说明宝宝信息时，MUST 使用生日接口字段 `babyName`、`birthday`、`sex`。系统 MUST NOT 读取 `gender` 作为性别。`sex` 为 `0` 时 MUST 写成女，为 `1` 时 MUST 写成男，其它值或缺失时 MUST 写成未知。`babyName` 非空时 MUST 写入名字；空串 MUST NOT 写成名字。月龄 MUST 由 `birthday` 用现有上海日历计算并写成「N 个月」；`birthday` 为 `0`、空或无法解析时月龄 MUST 为未知。系统 MUST NOT 把 `sex` 的原始数字作为画像提示交给模型。

#### Scenario: 女宝且有生日

- **WHEN** 画像 `sex` 为 `0`、`babyName` 为非空名字、`birthday` 为可解析的 Unix 秒
- **THEN** 提示词中的性别 MUST 为女
- **AND** MUST 包含该名字与计算出的月龄
- **AND** MUST NOT 出现 `sex=0`

#### Scenario: 男宝

- **WHEN** 画像 `sex` 为 `1`
- **THEN** 提示词中的性别 MUST 为男

#### Scenario: 性别或生日缺失

- **WHEN** `sex` 不是 `0` 或 `1`，或 `birthday` 为 `0`
- **THEN** 对应项 MUST 为未知
- **AND** 系统 MUST NOT 假设具体月龄或性别

### Requirement: 诊疗与软回复使用同一套说法

诊疗用户消息与覆盖缺口软回复 MUST 使用上述同一套名字、性别与月龄说法。软回复在没有宝宝画像时 MUST 明确没有基础信息。预测算法快照 MUST 仍只使用已有缓存；缓存不存在或过期时 MUST NOT 为该回复重新计算。

#### Scenario: 软回复不再只剩性别数字

- **WHEN** 失败软回复注入宝宝基础信息且画像含 `sex` 与 `birthday`
- **THEN** 用户消息 MUST 含译后的性别与月龄
- **AND** MUST NOT 只包含 `sex=0` 这类原始键值

#### Scenario: 无预测快照不重算

- **WHEN** 设备上没有未过期的预测算法快照
- **THEN** 软回复 MUST 标明没有预测算法快照
- **AND** MUST NOT 当场重算预测
---

### Requirement: Address the parent as a knowledgeable bestie

面向用户的 tip、clinic 以及 intent 内嵌 suggest/conversation 走 `clinic_answer` 的路径的系统提示词 SHALL 将角色定位为对家长说话的**育儿专家**：懂喂养与宝宝日常，语气清晰温和；SHALL NOT 以「儿科医生助手」或「专业诊疗建议」作为默认自我定位；SHALL NOT 以「智能陪伴闺蜜」作为默认人设。

#### Scenario: Clinic system prompt is companion-oriented
- **WHEN** clinic 流式接口构建生成用系统提示词
- **THEN** 提示词要求对家长使用「你」、以育儿专家口吻交流，并体现非医生诊疗定位

#### Scenario: Tip system prompt is companion-oriented
- **WHEN** tip 流式接口构建生成用系统提示词
- **THEN** 提示词要求育儿专家式短开场，而非闺蜜陪伴剧本或说明书式注意事项清单口吻

### Requirement: Feeding knowledge is background only

生成提示词 SHALL 允许使用喂养历史与知识库作为背景，但 SHALL 要求模型不做诊断、不开具药物剂量或处方、不做决断式医疗结论，并在家长明显担心身体状况时温和提醒可咨询医生或就医（非恐吓、非闺蜜演戏口吻）。

#### Scenario: Safety boundaries retained in colloquial form
- **WHEN** 构建 tip 或 clinic 系统提示词
- **THEN** 提示词包含不做诊断/不开药，以及必要时劝就医的约束

### Requirement: Colloquial output shape

tip 与 clinic 的输出要求 SHALL 优先自然口语段落；tip SHALL NOT 强制「当下总结 + 下一步注意事项」这类说明书式双标题结构作为唯一合法格式。

#### Scenario: Tip no longer mandates checklist headings
- **WHEN** 构建 tip 系统提示词的输出格式要求
- **THEN** 不再要求必须输出「## 当下总结」与「## 下一步注意事项」固定标题结构

### Requirement: HTTP routes unchanged

本能力 SHALL NOT 删除或重命名 `/v1/tip/stream`、`/v1/clinic/stream` 等既有 HTTP 路径；人格变更通过提示词与生成行为体现。

#### Scenario: Tip and clinic endpoints still exist
- **WHEN** 客户端分别请求 `/v1/tip/stream` 与 `/v1/clinic/stream`
- **THEN** 路由仍然存在并可返回流式响应
---

### Requirement: Ground replies in chat and feeding history when present

For **clinic** answer generation when `needs_history` is true (or history is forced), when recent companion chat context is present in the user message, the prompts SHALL require the reply to reference the prior turn before answering the current question; when feeding history is present, the prompts SHALL require the reply to cite one relevant history fact (time, count, or interval) and then respond accordingly. Prompts SHALL NOT describe feeding history as optional.

#### Scenario: Chat context present on history-needed clinic path
- **WHEN** clinic `needs_history` is true and `chat_context` is non-empty in the clinic user message builder
- **THEN** the closing instruction requires naming or clearly alluding to the prior conversation before answering

#### Scenario: Feeding history present on history-needed clinic path
- **WHEN** clinic `needs_history` is true and feeding history is injected into the clinic user message
- **THEN** the closing instruction requires citing one relevant history fact in the reply

#### Scenario: Both present on history-needed clinic path
- **WHEN** clinic `needs_history` is true and both chat context and feeding history are injected
- **THEN** prompts require weaving both into a short grounded reply without inventing facts

#### Scenario: Tip still grounds when evidence injected
- **WHEN** tip user message builder injects non-empty chat context or feeding history
- **THEN** tip closing instructions still require the corresponding citation behavior

### Requirement: Clinic no-history path forbids memory citation instructions

When clinic generates with `needs_history=false` (and not force-needs-history), system and closing prompts SHALL forbid instructing the model to cite “上次你说” / 喂养记录类依据，and the user message SHALL omit feeding-history and chat-context grounding blocks so answers remain globally reusable for Q&A promotion.

#### Scenario: No-history clinic prompt omits citation mandates
- **WHEN** clinic answer prompts are built with `needs_history=false`
- **THEN** they do not include hard requirements to name prior chat or feeding records
- **AND** they still forbid fabricating such citations

### Requirement: Clinic no-history path solicits user affirmation

When clinic generates with `needs_history=false` (and not force-needs-history), system and closing prompts SHALL require the reply to end with a short, colloquial ask whether the parent finds this response right/useful (so they can accept or reject for the implicit flywheel). The ask SHALL NOT be a formal survey or rating request.

#### Scenario: No-history closing asks for affirmation
- **WHEN** clinic answer prompts are built with `needs_history=false`
- **THEN** closing instructions require lightly asking if the parent affirms the reply
- **AND** history-needed clinic prompts are not required to use this affirmation closing

### Requirement: Persona prompts apply to clinic only after tip removal

育儿专家人设与 grounded 提示词约定 SHALL 仅约束存活的 clinic（及共享会话续聊）路径。系统 MUST NOT 再要求 tip 开场提示词遵循原 tip 人格义务。

#### Scenario: No tip persona obligation

- **WHEN** tip agent 已删除
- **THEN** 不得再将 tip_answer system 作为验收对象
---

### Requirement: Guiding follow-up for two-way dialogue

Clinic and tip answer prompts SHALL NOT hard-require ending every reply with a guiding follow-up (open question or light either/or) as a bestie dialogue hook. Prompts MAY omit dialogue-hook instructions entirely. Point-query and summary answers SHALL still state injected record facts first when history is used.

#### Scenario: Advice prompt requires dialogue hook
- **WHEN** the clinic or tip system prompt is built
- **THEN** it does not mandate appending a guiding follow-up topic

#### Scenario: Point-query still facts-first then guide
- **WHEN** the clinic system prompt describes point-query time answers
- **THEN** it requires stating injected record times first
- **AND** it does not require a light guiding follow-up afterward

### Requirement: Same-age peer-parent simulation when months known

Clinic and tip prompts SHALL NOT require a “if my child were this age…” peer-parent simulation line. When months are unknown, prompts SHALL still forbid inventing a same-age peer child. Baby age MAY still appear in the user message as factual context for the expert answer.

#### Scenario: Months known allows peer line
- **WHEN** clinic/tip prompts describe persona with known months available in context
- **THEN** they do not require a same-age peer-parent resonance line

#### Scenario: Months unknown forbids fake same age
- **WHEN** age is unknown
- **THEN** prompts forbid assuming a same-age peer child

### Requirement: Approximately eighty character budget

Advice, chit-chat, and tip opener prompts SHALL target roughly 80 Chinese characters (replacing the prior ~50 target). Point-query and summary MAY run slightly longer only as needed to state times/trends clearly, while still aiming near 80.

#### Scenario: Length target updated in prompts
- **WHEN** clinic and tip system prompts state length guidance for non-lookup or opener replies
- **THEN** they reference approximately 80 characters rather than 50

### Requirement: Grounded and safety rules retained

Prompts SHALL retain feeding-history citation when history is injected, SHALL NOT require chat citation when chat is injected, SHALL forbid fabricated memory when evidence is absent, and SHALL retain safety rules (no diagnosis, no drug doses/prescriptions, no decisive medical claims).

#### Scenario: No fabricated memory still present
- **WHEN** neither chat nor history is available
- **THEN** prompts still forbid inventing “last time” or “records show” about the user’s baby
---

### Requirement: Inject at most one high-scoring knowledge item

系统在将向量检索结果写入供 tip/clinic（及共用 search_vectors 的路径）生成用的 `knowledge` 时，SHALL 最多保留相似度最高的 1 条（K=1）。

#### Scenario: Multiple hits keep only top score
- **WHEN** 向量检索返回多条结果且最高分不低于门槛
- **THEN** State 中用于生成的 `knowledge` 列表长度 SHALL 为 1，且为相似度最高的那一条

### Requirement: Drop knowledge below score threshold 0.6

系统 SHALL 使用可配置的最小相似度门槛，默认值为 0.6；当最高分结果的 score 低于该门槛时，SHALL 将用于生成的 `knowledge` 置为空列表，并仍允许口语化陪伴回答。

#### Scenario: Low top score yields empty knowledge
- **WHEN** 最高分结果的 score 小于 0.6（或当前配置的门槛）
- **THEN** 生成提示词中的「可参考的知识」块 SHALL 不包含任何知识条目（knowledge 为空）

#### Scenario: High enough top score is injected
- **WHEN** 最高分结果的 score 大于或等于 0.6（或当前配置的门槛）
- **THEN** 该条知识 SHALL 出现在生成用的 knowledge 中

### Requirement: Companion dialogue window is three turns

系统 SHALL 将按 `device_no` 的陪伴会话最多保留最近 3 轮 user+assistant 对话（默认配置），截断与注入 `chat_context` 均遵守该上限。

#### Scenario: Fourth turn drops the oldest
- **WHEN** 会话已有 3 轮且再次成功追加 1 轮
- **THEN** 会话中仅保留最新的 3 轮

### Requirement: Flywheel knowledge ids match injected knowledge

系统在 tip/clinic 将会话 `last_suggestion.knowledge_ids` 写为与本轮用于生成的 `knowledge` 文档 id 一致；当 knowledge 为空时，knowledge_ids SHALL 为空。

#### Scenario: No knowledge means empty flywheel ids
- **WHEN** 本轮因分数门槛未注入任何知识并完成 tip 或 clinic 回答写入会话
- **THEN** 该轮 last_suggestion 的 knowledge_ids SHALL 为空列表

### Requirement: Feeding history volume unchanged by this change

本能力 SHALL NOT 要求修改喂养 `history_events` 写入提示词的条数上限逻辑。

#### Scenario: Feeding history slicing stays as before
- **WHEN** clinic 或 tip 构建含喂养记录的用户消息
- **THEN** 喂养记录条数截取规则不因本 change 被要求改为 3 条对话窗逻辑
---
---

### Requirement: Session keyed by device_no

系统 SHALL 以 `device_no` 作为陪伴会话的唯一主键，在 Python 侧持久化 tip 与 clinic 共享的对话状态。

#### Scenario: Tip and clinic share one session
- **WHEN** 同一 `device_no` 先调用 tip 流式接口再调用 clinic 流式接口
- **THEN** clinic 生成回答时可读取到该 tip 开场所在会话中的近期轮次

#### Scenario: Different devices are isolated
- **WHEN** 两个不同的 `device_no` 分别产生 tip 或 clinic 对话
- **THEN** 各自会话互不可见

### Requirement: Persist session in Redis with 7-day TTL

系统 SHALL 将会话存储在 Redis 中，TTL 为 7 天，并在成功写入会话后滑动续期。

#### Scenario: Session survives process restart within TTL
- **WHEN** 会话已写入且未超过 7 天无成功写入
- **THEN** Python 进程重启后仍可按 `device_no` 读回该会话

#### Scenario: Expired session starts fresh
- **WHEN** 会话超过 TTL 未获续期
- **THEN** 下一次 tip 或 clinic 请求按空会话处理并创建新会话数据

### Requirement: Keep at most five turns

系统 SHALL 每个会话最多保留最近 5 轮对话；一轮包含一条 user 消息与一条 assistant 消息；超出时删除最旧的整轮。

#### Scenario: Sixth turn drops the oldest
- **WHEN** 会话已有 5 轮且再次成功追加 1 轮
- **THEN** 会话中仅保留最新的 5 轮

### Requirement: Clinic appends real user and assistant turns

系统 SHALL 在 clinic 流式回答成功生成后，向该 `device_no` 会话追加一轮：user 为本次 `question`，assistant 为本次回答全文，并更新待判定建议元数据。

#### Scenario: Clinic continue after tip
- **WHEN** 会话中已有 tip 开场轮次，用户以同一 `device_no` 调用 clinic 并成功得到回答
- **THEN** 会话在 tip 轮次之后追加本轮 user/assistant，且总轮数不超过 5

### Requirement: Inject recent turns into generation context

系统 SHALL 在 tip 与 clinic 生成面向用户的回答时，将会话中近最多 5 轮对话注入提示上下文；喂养历史数据需求判断 SHALL NOT 将聊天轮次当作喂养事件历史。

#### Scenario: Clinic prompt includes prior tip turn
- **WHEN** clinic 为已有 tip 开场的 `device_no` 生成回答
- **THEN** 供 LLM 使用的上下文包含该 tip 轮次的内容摘要或全文（受 5 轮窗口限制）
---

### Requirement: Persist history grounding and QA match on last_suggestion

系统在 clinic（及共用 append 的 intent clinic 路径）成功写入 `last_suggestion` 时，SHALL 持久化：

- `history_grounded`：本轮回答是否按需要喂养史路径生成（`needs_history=true` 或强制拉史为 true）；缺省读取时若缺失则按 true 处理（保守，阻止误 promote）。
- `qa_match_id`：若本轮为 Q&A 捷径命中，则为命中条目 id；否则为空。

既有字段（`standalone_question`、`age_band`、`knowledge_ids` 等）保持兼容。

#### Scenario: No-history clinic turn records history_grounded false
- **WHEN** clinic 本轮 `needs_history` 为 false 且未强制拉史并成功 append_turn
- **THEN** `last_suggestion.history_grounded` SHALL 为 false

#### Scenario: QA hit records qa_match_id
- **WHEN** clinic 本轮 Q&A 捷径命中并成功 append_turn
- **THEN** `last_suggestion.qa_match_id` SHALL 等于命中条目 id

#### Scenario: Legacy session missing fields is conservative for promote
- **WHEN** 读回的 `last_suggestion` 无 `history_grounded` 字段
- **THEN** promote 逻辑 SHALL 视为已接地（不入库）

### Requirement: Companion session without knowledge or QA flywheel metadata

陪伴会话仍可以 `device_no` 共享 tip/clinic 近轮对话。系统 MUST NOT 要求 `last_suggestion` 携带 `knowledge_ids`、`qa_match_id` 或为通识/Q&A 飞轮服务的判定字段；MUST NOT 因缺少这些字段而失败。

#### Scenario: Tip and clinic still share turns

- **WHEN** 同一 `device_no` 先 tip 后 clinic
- **THEN** clinic 仍可读取近期对话轮次

#### Scenario: No flywheel fields required on append

- **WHEN** tip 或 clinic 成功追加一轮助手回答
- **THEN** 系统 MUST NOT 依赖写入 `knowledge_ids` / `qa_match_id` 才能完成会话持久化

### Requirement: Companion session without tip opening

陪伴会话 SHALL 仅由 clinic（及未来非 tip 入口）读写近轮对话。系统 MUST NOT 再提供 tip 开场写入 companion session 的路径。

#### Scenario: Tip does not append companion turns

- **WHEN** Python tip 模块已删除
- **THEN** 不存在 tip 路由向 companion_session 追加开场轮次的代码路径
---

### Requirement: Experienced bestie tone in companion prompts

Clinic answer prompts (and tip openers using the same product surface) SHALL instruct the model to reply as a parenting expert: clear, warm, grounded, non-clinical, without calling itself a doctor or pediatric assistant, and without a bestie-companion persona as the primary role.

#### Scenario: System prompt encodes persona
- **WHEN** the clinic answer system prompt is built
- **THEN** it includes guidance for parenting-expert tone and forbids doctor/assistant self-identification

### Requirement: Ground replies in chat and feeding history when present (variant 2)

When feeding history is present, the prompts SHALL require the reply to cite one relevant history fact (time, count, or interval) and then respond accordingly. When recent companion chat context is present in the user message, the prompts MAY allow using it as soft background and MUST NOT require the reply to reference the prior turn before answering. Prompts SHALL NOT describe feeding history as optional background-only for advice/chit-chat when history is injected.

#### Scenario: Chat context present
- **WHEN** `chat_context` is non-empty in the clinic (or tip) user message builder
- **THEN** the closing instruction does not require naming or clearly alluding to the prior conversation before answering

#### Scenario: Feeding history present
- **WHEN** feeding history is injected into the clinic (or tip) user message
- **THEN** the closing instruction requires citing one relevant history fact in the reply

#### Scenario: Both present
- **WHEN** both chat context and feeding history are injected
- **THEN** prompts require citing history and may optionally use chat as background without inventing facts

### Requirement: No fabricated memory when no evidence

When neither recent chat context nor feeding history is available, prompts SHALL forbid fabricating phrases like “last time you said” or “the records show”, while still allowing a short honest companion reply.

#### Scenario: No chat and no history
- **WHEN** the user message has empty/absent chat context and empty/absent feeding history
- **THEN** closing instructions forbid inventing prior-chat or record citations

### Requirement: Short reply budget for advice and openers

For advice/chit-chat and tip openers, prompts SHALL target roughly 50 Chinese characters. Point-query and summary clinic answers MAY be slightly longer when needed to state injected readable times or trends accurately.

#### Scenario: Advice length guidance
- **WHEN** the clinic system prompt describes non-lookup advice replies
- **THEN** it includes an approximately 50-character length target and instructs selecting at most one grounding fact

### Requirement: Safety rules retained

Prompts SHALL continue to forbid diagnosis, drug doses, and prescriptions, and SHALL keep point-query and summary rules that require using injected feeding records without fabricating times.

#### Scenario: Point query still record-bound
- **WHEN** the question is a time/last-event lookup
- **THEN** prompts still require answering from injected readable record times
---

### Requirement: Grounded prompts without tip path

有据提示词约定 SHALL 适用于 clinic 等存活陪伴路径。系统 MUST NOT 再要求 tip 路径注入或点名历史的 tip 专用义务。

#### Scenario: Tip grounded path removed

- **WHEN** tip 已删除
- **THEN** grounded 规格验收 MUST NOT 依赖 tip_graph
---

### Requirement: 意图路径不得调用 clinic agent

意图图与 `/v1/analyze/intent`、`/intent/stream` SHALL NOT 调用 `call_clinic_agent` 或 `clinic_graph`。陪伴会话的读写 SHALL 仅由 clinic/tip 路由承担。`feeding` 模块 MUST NOT 导入 `clinic` 模块。

#### Scenario: conversation 不读写陪伴会话
- **WHEN** 意图结果为 conversation
- **THEN** 本请求 SHALL NOT `append_turn` 到 companion session
- **AND** SHALL NOT 执行 clinic 隐式飞轮

#### Scenario: feeding 不导入 clinic
- **WHEN** 检查 feeding 意图图依赖
- **THEN** SHALL NOT 存在对 `app.clinic` 的导入（含 call_clinic_agent）
---

### Requirement: 对外回答的说话对象是孩子的家长

面向家长生成正文的系统提示词 MUST 写明说话对象是孩子的家长，并用「你」称呼对方。这些提示词 MUST NOT 把对方称为宝妈、宝爸或妈妈，也 MUST NOT 要求模型使用这些称呼。范围包括诊疗回答、查史日汇总兜底、无事件短猜、预测兜底、失败后的直接回答，以及给家长阅读的成长轨迹与留意提示词。事件解析、分句、时间与数量等内部提示词不在此范围。

#### Scenario: 回答不称宝妈

- **WHEN** 系统用上述对外提示词回答家长
- **THEN** 提示词 MUST 标明对方是孩子的家长
- **AND** 提示词 MUST NOT 指示模型称对方为宝妈、宝爸或妈妈

#### Scenario: 内部解析提示词保持原角色

- **WHEN** 系统调用事件对齐、分句或时间解析
- **THEN** 这些提示词 MUST NOT 因本要求改写角色句
---

### Requirement: Parenting expert persona for clinic and tip

Clinic and tip answer system prompts SHALL position the model as a parenting expert speaking to the parent: clear, warm, and restrained. Prompts SHALL NOT use a “闺蜜 / bestie companion” persona as the primary role, SHALL NOT require bestie-style emotional scripts or mandatory same-age peer lines (“我家要是这月龄…”), and SHALL NOT self-identify as a doctor or pediatric clinical assistant.

#### Scenario: Clinic system prompt is expert-oriented
- **WHEN** the clinic answer system prompt is built (needs_history true or false)
- **THEN** it describes a parenting-expert role to the parent
- **AND** it does not primarily require a bestie companion persona

#### Scenario: Tip system prompt is expert-oriented
- **WHEN** the tip answer system prompt is built
- **THEN** it describes a parenting-expert opener tone for the recorded event
- **AND** it does not primarily require a bestie companion persona

### Requirement: Cite feeding history when injected; chat optional

When feeding history is injected into the clinic or tip user message, prompts SHALL require the reply to cite one relevant history fact (time, count, or interval) before or within the answer. When companion `chat_context` is present, prompts MAY allow using it as background and MUST NOT require naming or alluding to a prior chat turn. Prompts SHALL forbid fabricating “上次你说” or “记录里” when the corresponding evidence is absent.

#### Scenario: Feeding history present requires citation
- **WHEN** feeding history is injected into the clinic or tip user message
- **THEN** closing or system guidance requires citing one relevant history fact

#### Scenario: Chat context present does not require citation
- **WHEN** `chat_context` is non-empty and feeding history may or may not be present
- **THEN** prompts do not require mandatory citation of the prior conversation
- **AND** prompts still forbid inventing prior-chat content that was not provided

#### Scenario: Neither present forbids fabricated memory
- **WHEN** chat context and feeding history are both absent/empty
- **THEN** prompts forbid inventing prior-chat or record citations

### Requirement: No solicitation of affirmation

Clinic and tip prompts SHALL NOT instruct the model to end with a request for the parent to affirm usefulness or correctness (e.g. 「说得对吗」「有用吗」「认不认」) for implicit-feedback harvesting or dialogue closure.

#### Scenario: No-history clinic path has no affirmation ask
- **WHEN** clinic prompts are built with `needs_history=false`
- **THEN** closing instructions do not require soliciting parent affirmation

#### Scenario: Tip opener has no affirmation ask
- **WHEN** the tip answer prompt closing is built
- **THEN** it does not require soliciting parent affirmation

### Requirement: Non-decisive medical safety

Prompts SHALL forbid disease diagnosis, drug doses, and prescriptions, and SHALL avoid decisive medical conclusions. When the parent appears worried about health, prompts SHALL allow a gentle suggestion to consult a clinician without alarmist wording.

#### Scenario: Safety bounds in expert prompts
- **WHEN** clinic or tip system prompts are built
- **THEN** they include no-diagnosis / no-prescription constraints and non-alarmist medical deferral
---
