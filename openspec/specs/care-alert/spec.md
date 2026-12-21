# care-alert

## Purpose

护理留意点分析、压缩历史、静态/内联提示与最少一条约束的行为规格。 Care-alert prompts and stream contracts without external prompt flywheels.

<!-- migrated-from: care-alert-compact-history, care-alert-inline-system-prompt, care-alert-knowledge-flywheel, care-alert-min-one-with-age, care-alert-prompt-dedupe, care-alert-prompt-flywheel, care-alert-static-prompt -->

## Requirements

### Requirement: Care-alert history uses compact two-day lines

Care-alert analyze prompts SHALL inject feeding/care history as compact aggregated lines, not full JSON. History SHALL be aggregated by Shanghai calendar day and `eventName` into lines of the form `{dayLabel}·{eventName}·{clockList}·{totalSegment}` where:

- `dayLabel` is a calendar date relative to the prompt logic day (or Shanghai "now" when logic day is absent): `MM-DD` when the event year equals the anchor year, otherwise `YYYY-MM-DD`
- `dayLabel` MUST NOT be the.

#### Scenario: Aggregated line for timer events
- **WHEN** care-alert builds the user message and the same eventName occurs multiple times on one calendar day as timer events with valid start/end
- **THEN** one line is emitted for that day and name with ascending `HH:MM` clocks and a `总时长XhYm` total
- **AND** the history line does not contain an eventId

#### Scenario: Aggregated line for count events with unit
- **WHEN** care-alert builds history for count events sharing a name on one calendar day with eventNumber values and an eventUnit
- **THEN** the line uses `总量` equal to the sum of eventNumber followed by that unit
- **AND** clocks are listed as `HH:MM` joined by `/`

#### Scenario: One-shot events use occurrence count
- **WHEN** care-alert aggregates one-shot events for a name on one calendar day
- **THEN** the total segment is `{N}次` where N is the number of occurrences that day

#### Scenario: Days older than yesterday are included when present
- **WHEN** history_events include records from before yesterday (Shanghai) with parseable dates
- **THEN** those records are included in the compact history block with calendar dayLabel

#### Scenario: Same-year day label omits year
- **WHEN** an event date is in the same calendar year as the logic-day anchor
- **THEN** dayLabel is formatted as `MM-DD`

#### Scenario: Cross-year day label includes year
- **WHEN** an event date is in a different calendar year from the logic-day anchor
- **THEN** dayLabel is formatted as `YYYY-MM-DD`

#### Scenario: Same-day lines sorted by event name; newer days first
- **WHEN** multiple distinct eventNames occur on multiple calendar days
- **THEN** lines for newer calendar dates appear before older dates
- **AND** within one date, lines are sorted by eventName

### Requirement: Separate eventName to eventId legend

When event ids are available, care-alert prompts SHALL include a separate short legend mapping distinct eventName to eventId for LLM to fill `eventId` in JSON output. The legend MUST NOT be inlined into each history line.

#### Scenario: Legend lists name equals id
- **WHEN** compact history is built and events have eventIds
- **THEN** the prompt includes a separate name-to-id block (e.g. `哺乳=12`)
- **AND** history lines remain without ids

### Requirement: Care-alert fetch window is last two days

Care-alert analyze data preparation SHALL request history for approximately the last two calendar days (yesterday 00:00 Shanghai through now), not a seven-day default window.

#### Scenario: Analyze uses two-day range
- **WHEN** care-alert analyze starts data preparation
- **THEN** its data_requirement time_range targets the last two days (e.g. last_2_days)

### Requirement: Care-alert knowledge uses global top_k

Care-alert analyze SHALL inject qualified mother_baby_knowledge using the same global `knowledge_prompt_top_k` (default 1) and score/quality gates as clinic/tip. It MUST NOT set a care-alert-only higher top_k override.

#### Scenario: Same cap as clinic
- **WHEN** care-alert runs vector search and filtering
- **THEN** at most `knowledge_prompt_top_k` hits are retained for prompt/flywheel ids
- **AND** no care-alert-specific top_k override is applied
---

### Requirement: Care-alert system prompt is inlined from former prompt.json

护理留意分析的 system 提示词 SHALL 以内联代码常量提供，内容 MUST 以变更实施时仓库中 `data/care_alert/prompt.json` 的 `output_format`（及必要 guidance）为准迁入，并 SHALL 追加内部思考须使用中文的约束。系统 MUST NOT 再通过 `prompt_store.load_or_bootstrap_prompt` 从磁盘加载 system。

#### Scenario: Analyze does not read prompt.json

- **WHEN** 执行 care_alert analyze（同步或流式）
- **THEN** 构建 system 提示词 MUST NOT 依赖存在 `data/care_alert/prompt.json`

#### Scenario: Production wording preserved

- **WHEN** 对比迁入后的 system 常量与实施前 `prompt.json` 的 `output_format`
- **THEN** 判定口径与输出 JSON schema 要求 SHALL 实质一致（允许仅增加中文思考等约束句）
---

### Requirement: History plus qualified knowledge decide care alerts

Care-alert analyze SHALL instruct the LLM to use recent feeding/care history as factual signals and, when present, qualified mother-baby knowledge snippets to calibrate whether an item is worth surfacing. The system SHALL NOT invent knowledge citations. When knowledge is empty after retrieval filters, the model MAY judge from history alone cautiously or return an empty items list; accuracy SHALL take priority over filling the list.

#### Scenario: Both history and knowledge present
- **WHEN** analyze has non-empty history_events and non-empty filtered knowledge
- **THEN** the care-alert prompts require using both to decide whether to emit each留意 item

#### Scenario: No qualifying knowledge
- **WHEN** vector retrieval yields no knowledge above similarity/quality thresholds
- **THEN** the prompt knowledge block is empty or explicitly「无」
- **AND** prompts forbid fabricating knowledge grounds and forbid stuffing unrelated knowledge

### Requirement: Do not force-inject unqualified knowledge

When `search_vectors` (or equivalent) leaves `knowledge` empty due to score/quality filters, care-alert analyze MUST NOT replace it with orchestration `kg_context` (or similar) as if it were qualified retrieved knowledge for flywheel or grounding.

#### Scenario: Empty retrieval stays empty
- **WHEN** filtered knowledge is empty and request carries kg_context
- **THEN** analyze does not copy kg_context into the knowledge list used for prompting and flywheel ids

### Requirement: Persist suggestion to knowledge_ids mapping

After analyze produces items with `suggestionId` values, the system SHALL persist a mapping from each `suggestionId` to the knowledge document ids that were injected into that analyze turn’s prompt (`extract_knowledge_ids`). Mapping TTL SHALL be at least several days (default 7). Missing knowledge ids SHALL still create a mapping with an empty list or skip write; either way feedback MUST remain non-fatal.

#### Scenario: Analyze writes mapping for each suggestion
- **WHEN** analyze returns one or more items each with suggestionId and the turn used knowledge ids [A,B]
- **THEN** each suggestionId can be resolved to knowledge ids including A and B (or the recorded list for that turn)

#### Scenario: Analyze with empty knowledge
- **WHEN** analyze completes with empty knowledge
- **THEN** feedback for those suggestionIds does not update quality scores (no ids) and still returns ok

### Requirement: Fixed-intent feedback updates knowledge quality

`POST /v1/care-alert/feedback` with `intent=follow_up` SHALL apply positive knowledge quality updates to mapped ids; `intent=ignore` SHALL apply negative updates. The handler SHALL return ok on success and MUST NOT fail the HTTP contract when mapping is missing or a single id update fails (log and continue). Free-text NLP SHALL NOT be required.

#### Scenario: follow_up raises quality
- **WHEN** feedback intent is follow_up and mapping has knowledge ids
- **THEN** each id receives a positive update equivalent to clinic helpful feedback

#### Scenario: ignore lowers quality
- **WHEN** feedback intent is ignore and mapping has knowledge ids
- **THEN** each id receives a negative quality update

#### Scenario: Missing mapping still ACKs
- **WHEN** suggestion_id has no mapping
- **THEN** response is ok=true and no quality update is required
---

### Requirement: At least one care-alert item when recent history is usable

When care-alert analyze has non-empty compact recent history (last two days) and a non-empty event name↔id legend sufficient to fill `eventId`, the system SHALL return at least one item in `items`. When history is empty or no reliable legend exists, the system MAY return an empty `items` list.

#### Scenario: History and legend present yields non-empty items
- **WHEN** analyze completes with usable last-two-days history_events and a non-empty event id legend
- **THEN** the response `items` array contains at least one element
- **AND** each returned item includes a valid `eventId` from that legend

#### Scenario: No history allows empty items
- **WHEN** analyze has no usable last-two-days history (compact history empty or equivalent「无」)
- **THEN** `items` MAY be empty

#### Scenario: History without legend allows empty items
- **WHEN** history exists but no event name↔id legend can be built
- **THEN** `items` MAY be empty rather than inventing `eventId` values

### Requirement: Baby age must drive care-alert judgment

Care-alert prompting and any deterministic fallback item SHALL incorporate baby age months when known. The model instructions MUST require choosing and phrasing留意 points in light of age. When age is unknown, the system MUST NOT fabricate a specific age or age-norm statistics; it MAY still emit an item if history+legend rules require one, with age left unspecified.

#### Scenario: Known age appears in runtime prompt
- **WHEN** `baby_age_months` is a known integer for the analyze turn
- **THEN** the user (runtime) prompt includes that age
- **AND** system/bootstrap rules require using that age when deciding whether and how to surface items

#### Scenario: Fallback item carries age when known
- **WHEN** a deterministic fallback item is synthesized because the LLM returned empty items despite usable history and legend, and age is known
- **THEN** the fallback item’s reasons include `ageMonths` equal to that known age (or equivalent field)
- **AND** the summary does not invent unrelated age-norm claims

#### Scenario: Unknown age does not invent norms
- **WHEN** baby age is unknown and an item is still produced under the history rules
- **THEN** the system does not invent a concrete month age or fake median/expectation numbers solely from age norms

### Requirement: Prompt and bootstrap align with min-one and age rules

The bootstrapped local `output_format` and the runtime user guidance for care-alert SHALL instruct that usable recent history requires at least one item, that empty `items` is only for no-history or no-legend cases, and that baby age must be considered. Guidance that tells the model to return empty `items` whenever history is merely “unclear” MUST NOT remain as the primary rule when history+legend are usable.

#### Scenario: User guidance no longer prefers empty on unclear history alone
- **WHEN** building the care-alert user message for a turn with history
- **THEN** the guidance does not primarily tell the model to return empty items solely because history is unclear
- **AND** it requires at least one item when history and legend are usable, considering baby age

### Requirement: Deterministic fallback when LLM returns empty

If after LLM generation and normalization `items` is empty while usable last-two-days history and a non-empty legend exist, the system SHALL synthesize at least one soft care-alert item from history (valid `eventId` from the legend, non-diagnostic tone) so the min-one rule holds without inventing knowledge-base citations.

#### Scenario: Empty LLM output gets one soft item
- **WHEN** the LLM returns no usable items and history+legend are usable
- **THEN** analyze still returns at least one normalized item with suggestionId, eventId, summaryLine, followUpPrompt, and reasons
---

### Requirement: Care-alert user message carries runtime data only

Care-alert analyze user messages SHALL include runtime instance fields (baby age line, sex, logic day, recent aggregated history block, event name↔id legend, and optional orchestration history summary when present). The user message MUST NOT restate the full set of judgment policies that already appear in the persisted system `output_format` (min-one when history+legend usable, empty-list conditions, contrastive-example handling, eventId legend rules, non-diagnostic stance).

#### Scenario: User message without duplicated policy paragraph
- **WHEN** care-alert builds the user message for an analyze turn
- **THEN** the message includes age, logic day, and history/legend blocks as applicable
- **AND** it does not contain a long instructional paragraph that repeats system min-one / empty-list / contrastive-example / eventId policies

### Requirement: Care-alert system output_format is the sole compressed policy source

The default persisted care-alert `output_format` SHALL be the sole source of static judgment and JSON output rules for analyze. It MUST use「近期记录」wording (not locking the window to today/yesterday only), MUST retain: min-one when recent history and legend are usable, empty items only when history empty or legend cannot supply eventId, age participation without fabricating unknown age, no invented knowledge-base citations, eventId from legend, contrastive examples as global.

#### Scenario: Bootstrap or migrate uses compressed recent-history wording
- **WHEN** the care-alert prompt document is bootstrapped or migrated to the new document version
- **THEN** `output_format` describes recent history (近期) without requiring only today and yesterday
- **AND** min-one and empty-list rules remain present once
- **AND** existing contrastive_examples are preserved on migrate

#### Scenario: Flywheel rejects history instance lines under new label
- **WHEN** a prompt write embeds a concrete「近期记录」instance transcript in place of runtime injection
- **THEN** validation rejects the document
---

### Requirement: Care-alert analyze does not use knowledge retrieval

Care-alert analyze SHALL NOT call vector knowledge retrieval (`search_vectors` or equivalent) and SHALL NOT inject mother-baby knowledge snippets or orchestration `kg_context` into the LLM prompt used to decide留意 items. Decisions SHALL be based on recent history signals, baby age (when known), output-format rules, and any persisted contrastive feedback examples.

#### Scenario: Graph skips knowledge search
- **WHEN** a care-alert analyze request is executed
- **THEN** the care-alert graph path does not invoke knowledge vector search for that request

#### Scenario: kg_context is not prompt ground truth
- **WHEN** the request carries `kg_context` and filtered knowledge would have been empty
- **THEN** analyze does not treat `kg_context` as qualified knowledge in the prompt

### Requirement: Load global prompt from local volume directory

The system SHALL load the global care-alert prompt projection from a configured local directory (default under `/app/data/care_alert`, intended to be a Docker bind/volume). The directory path SHALL be configurable via environment settings consistent with env-config naming (no `PYTHON_AI_TALK_` prefix).

#### Scenario: Existing prompt file is used
- **WHEN** the configured directory contains a valid `prompt.json` (or equivalent agreed filename)
- **THEN** analyze uses that file’s static prompt blocks for the LLM system (or equivalent) content

#### Scenario: Missing file bootstraps default
- **WHEN** the prompt file is missing at startup or first analyze
- **THEN** the system writes a default template into the directory and uses that template
- **AND** the default template includes output-format rules and does not embed a concrete baby age or a concrete history transcript

### Requirement: Dynamic age and history are runtime-only

Baby age and recent history (and event-id legend derived from history) MUST be supplied at request render time. Persisted prompt files MUST NOT store per-request age values or history transcripts as frozen instance text. After any flywheel rewrite, the system MUST reject or refuse to persist a prompt that embeds such instance values in place of runtime injection.

#### Scenario: Two analyzes differ in age and history
- **WHEN** two analyze calls have different `baby_age_months` and different history_events
- **THEN** each call’s user-facing prompt content reflects that call’s age and history
- **AND** the on-disk prompt projection is not required to change between the two calls solely due to those dynamic fields

#### Scenario: Flywheel cannot freeze dynamic fields
- **WHEN** a flywheel rewrite would write concrete age or history transcript into the persisted prompt file
- **THEN** the system does not replace the previous valid prompt with that invalid content

### Requirement: Initial prompt composition and flywheel examples block

The bootstrapped prompt SHALL include output-format (and hard JSON/schema rules). After feedback-driven updates, the persisted prompt MAY additionally include a bounded user-feedback contrastive-examples block. Analyze SHALL include that examples block when non-empty.

#### Scenario: Fresh install has no examples
- **WHEN** only the bootstrap prompt exists
- **THEN** analyze still runs with output format plus runtime age and history
- **AND** contrastive examples are empty or explicitly absent

#### Scenario: After flywheel update examples appear
- **WHEN** the prompt file contains a non-empty contrastive-examples section within the configured size limit
- **THEN** analyze includes that section for the LLM as global guidance (not as this baby’s records)

### Requirement: Persist suggestion snapshot for feedback attribution

After analyze produces items with `suggestionId` values, the system SHALL persist a short-lived mapping from each `suggestionId` to a snapshot of that item sufficient for feedback attribution (at least event identity and reason-type / signal strength summary). Mapping TTL SHALL be at least several days (default 7). The mapping MUST NOT be required to include knowledge document ids.

#### Scenario: Analyze writes snapshot per suggestion
- **WHEN** analyze returns one or more items each with suggestionId
- **THEN** each suggestionId can be resolved to a non-knowledge snapshot for feedback handling

### Requirement: Fixed-intent feedback drives prompt flywheel not knowledge scores

`POST /v1/care-alert/feedback` with `intent=follow_up` or `intent=ignore` SHALL record feedback against the suggestion snapshot into a durable local ledger under the care-alert data directory and SHALL NOT update `mother_baby_knowledge` quality scores for care-alert. The handler MUST return ok when mapping is missing or flywheel side effects fail (log and continue). Free-text NLP SHALL NOT be required.

#### Scenario: follow_up and ignore append ledger
- **WHEN** feedback arrives with a valid suggestion snapshot and intent follow_up or ignore
- **THEN** a ledger entry is recorded for later aggregation
- **AND** no care-alert path calls knowledge quality score updates

#### Scenario: Missing mapping still ACKs
- **WHEN** suggestion_id has no mapping
- **THEN** response is ok=true and prompt rewrite is not required

### Requirement: Contrastive examples for conflicting similar feedback

When aggregating feedback for the global prompt, the system SHALL represent conflicting outcomes for similar suggestion types as contrastive examples (positive vs negative vs explicit tension), and MUST NOT collapse opposite intents for the same type into a single net-score slogan that erases the conflict.

#### Scenario: Same type opposite intents retained
- **WHEN** the ledger contains both follow_up and ignore for the same reason type (or event class) under different signal-strength bands
- **THEN** the rendered contrastive-examples block preserves both “prefer surface” and “prefer suppress” guidance (or an explicit tension line)
- **AND** does not keep only the majority vote as the sole line for that type

### Requirement: Bound examples length and rewrite safely

The contrastive-examples section written into the prompt file MUST NOT grow without bound. The system SHALL enforce a configured maximum size for that section, aggregate by type/signal slots, and rewrite the prompt file atomically (and with locking sufficient for concurrent writers on the same volume). Low-evidence slots MAY be omitted.

#### Scenario: Oversized draft is not persisted
- **WHEN** a rewrite produces contrastive-examples text exceeding the configured maximum
- **THEN** the system truncates, re-aggregates, or aborts the write so the persisted section stays within the limit
- **AND** a previously valid prompt file remains usable if the write is aborted

#### Scenario: Restart keeps prompt
- **WHEN** the process restarts and the Docker volume still contains the prompt file
- **THEN** analyze loads the same persisted prompt projection (including examples if present)
---

### Requirement: Care-alert analyze uses static prompt only

护理留意分析 SHALL 使用静态 system/prompt 模板（例如本地 `prompt.json` 的 `output_format` 或等价内联文案）结合运行时注入的月龄与历史摘要生成留意项。系统 MUST NOT 根据用户反馈重写对比样例块，MUST NOT 维护 care_alert 反馈 ledger 或 suggestion→快照飞轮映射作为产品闭环。

#### Scenario: Analyze without flywheel rewrite

- **WHEN** 调用 `POST /v1/care-alert/analyze`（或流式等价）
- **THEN** 系统完成分析且不依赖对比样例飞轮重写结果

### Requirement: Care-alert feedback endpoint removed

系统 MUST NOT 提供 `POST /v1/care-alert/feedback`。对该路径的请求 SHALL 不由本服务作为飞轮 ACK 处理（路由不存在，由框架返回 404 或未挂载）。

#### Scenario: Feedback route absent

- **WHEN** 客户端请求 `POST /v1/care-alert/feedback`
- **THEN** 本服务 MUST NOT 执行 ledger 写入或 prompt 重写，且 MUST NOT 将该路径注册为有效业务路由
---
