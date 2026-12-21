# feeding-intent

## Purpose

喂养意图识别、切段、CRUD 轨道、会话连续与意图播报路径的行为规格。 Primary product path for recording and clarifying feeding actions.

<!-- migrated-from: asleep-local-create, create-skip-locate, cud-nontimer-same-instant, delete-known-leaf-short-circuit, event-soft-candidate-confirm, feeding-action-storage, feeding-intent-user-confirmation, intent-active-timing-eta, intent-analysis, intent-barge-in-buffer, intent-checkpoint-confirm, intent-crud-rails, intent-dim-llm-fallback, intent-dim-local-rules, intent-dim-resolve, intent-direct-execute-resolved, intent-events-envelope, intent-homophone-normalize, intent-independent-run, intent-llm-domain-persona, intent-llm-thinking-off, intent-llmclient-usage, intent-post-processing, intent-prompt-dedupe, intent-recent-talk-3min, intent-remark-field, intent-segment-multidim, intent-segment-remark, intent-session-continuity, intent-shape-llm-fallback, intent-slot-overlay, intent-state-field-alignment, intent-stream-response, intent-target-type-routing, intent-time-dayword-local, intent-timer-closed-interval, one-event-number-create-delete, one-event-receipt-omit-number, parent-event-disambiguation, parent-point-leaf-by-time, pending-reply-resolution, point-speak-local-rules, qa-fast-path, read-kin-retry, remark-filler-strip, remark-need-local-rule, timer-only-end-rewrite -->

## Requirements

### Requirement: Asleep utterance is a local create

没有疑问词时，「睡着了」MUST 由记一笔本地规则判为 create。系统 MUST NOT 为此查询操作飞轮，也 MUST NOT 调用顶层轨模型。「睡醒了」MUST 仍为结束计时。「睡了多久」MUST 仍为查记录。

#### Scenario: Falling asleep skips the operation model

- **WHEN** 用户说「睡着了」
- **THEN** 操作轨 MUST 为记一笔
- **AND** MUST NOT 调用顶层轨模型

#### Scenario: Waking up stays an end

- **WHEN** 用户说「睡醒了」
- **THEN** 操作轨 MUST 仍为结束计时
- **AND** MUST NOT 判成记一笔

### Requirement: Asleep utterance is not a remark detail

判断是否还有备注明细时，系统 MUST 把「睡着了」与「睡了」一样剥掉。剥完没有剩余描述时，备注 MUST 为空，且 MUST NOT 查询备注飞轮，MUST NOT 调用备注模型。

#### Scenario: Asleep alone has an empty remark

- **WHEN** 用户说「睡着了」且事件已定
- **THEN** 备注 MUST 为空
- **AND** MUST NOT 调用备注抽取模型
---

### Requirement: Create-only batches do not resolve locate

当本批待落库项里没有修改也没有删除时，系统 MUST NOT 调用改删定位。记一笔的开始时间 MUST 仍由句中已解析的钟点写入新记录。

#### Scenario: Morning clock creates a new row

- **WHEN** 用户说「早上8点吃了120配方奶」且本批只有记一笔
- **THEN** 系统 MUST NOT 调用改删定位
- **AND** 新记录的开始时间 MUST 为该句解析出的早上 8 点

### Requirement: Mixed batches still locate mutations

同一批同时含有记一笔和修改或删除时，系统 MUST 仍解析定位策略，且 MUST 只把该策略用于修改和删除。

#### Scenario: Create beside an update still locates the update

- **WHEN** 同一批既有记一笔又有修改
- **THEN** 系统 MUST 为修改解析定位策略
- **AND** 记一笔 MUST NOT 被改成覆盖最近一条旧记录
---

### Requirement: Non-timer create and update SHALL store one instant

When persisting create or update for an event whose catalog type is not timer, the system MUST set start time and end time to the same Unix second. When both are present and differ, the system MUST use the end time for both. When only the start time is present, the end time MUST copy the start time. Timer events that are still open MUST keep an empty or zero end. Timer events that are a closed duration record MUST keep an end later than the start when the utterance.

#### Scenario: Non-timer with two clocks collapses to end

- **WHEN** 用户补记非计时事件且模型给出的开始与结束不是同一时刻
- **THEN** 落库的开始与结束 MUST 相同
- **AND** MUST 采用结束时间作为该时刻

#### Scenario: Timer duration unchanged

- **WHEN** 用户补记一段计时事件的真实起止
- **THEN** 系统 MUST 保留开始早于结束
- **AND** MUST NOT 把两者收成同一时刻
---

### Requirement: 删除且唯一叶子时停掉备注数量时间

当目标为删除且事件已解析为唯一叶子时，系统 MUST 跳过备注明细、数量和时间。系统 MUST NOT 为此读取宝宝画像、查询备注飞轮、调用备注模型或记录备注缺口。数量 MUST 保持为空，且 MUST NOT 因缺量发起追问。系统 MUST NOT 从该段解析钟点或日词时间窗。反查或别名使用过的关键字 MUST NOT 写入该删除事件的备注。

#### Scenario: 词典命中叶子后不再问备注

- **WHEN** 用户说「删掉配方奶」且「配方奶」在事件词典中命中为叶子
- **THEN** 系统定为删除该叶子，且不调用备注模型、不解析数量、不解析时间

#### Scenario: 事件名未定仍反查

- **WHEN** 用户要删除，且词典、别名和说法飞轮都未命中事件
- **THEN** 系统仍按历史备注反查事件名；唯一命中叶子后，再停掉备注明细、数量和时间

#### Scenario: 父事件先猜叶子

- **WHEN** 删除命中的是父事件
- **THEN** 系统仍用附近历史猜叶子；猜成唯一叶子后，停掉备注明细、数量和时间

### Requirement: 纯删除无定位词时直接删最近一条

当本批待落库项全部是删除，且句中没有既有定位说法时，系统 MUST 使用最近一条作为选行策略。系统 MUST NOT 为此查询定位飞轮、调用定位模型或记录定位缺口。句中命中既有定位说法时，系统 MUST 采用该本地定位结果。本批含修改时，系统 MUST 保持既有定位解析。

#### Scenario: 无定位词

- **WHEN** 本批只有删除，且句子不含「正在进行」「已完成」「最近一条」等既有定位说法
- **THEN** 系统按该事件最近一条选行，且不调用定位模型

#### Scenario: 有定位词

- **WHEN** 用户说「删掉正在进行的配方奶」且「配方奶」已是唯一叶子
- **THEN** 系统按进行中记录选行

#### Scenario: 记一笔不受影响

- **WHEN** 用户说「吃了120毫升配方奶，有点凉」
- **THEN** 备注明细、数量和时间仍按记一笔路径处理
---

### Requirement: EVENT 软候选须确认后方可执行

当段 EVENT 维经词典名、`extra_names`、短说法向量高置信命中与 Go 备注反查仍未得到唯一 `event_id`，且 EVENT 小 LLM 返回一个或多个表内候选时，系统 SHALL 进入确认或消歧 pending，MUST NOT 在用户确认/点选之前执行落库、查史播报或预测播报，MUST NOT 写入事件短说法飞轮。候选 `event_id`/`event_name` MUST 来自注入的字典叶子表；MUST NOT 编造表外 id 或新建事件类型。

#### Scenario: 午饭预测问单候选软确认
- **WHEN** 用户说「接下来几点钟吃午饭」，TYPE 已判定为 read 且 `read_source=predict`，EVENT 梯子未硬命中，EVENT 小 LLM 唯一候选为表内「辅食」
- **THEN** 系统 SHALL 返回叶子软确认，话术 SHALL 询问用户是否在问接下来几点钟吃辅食（或语义等价，须点出「辅食」）
- **AND** MUST NOT 仅返回「无法识别对应的事件「午饭」」
- **AND** MUST NOT 在确认前调用预测播报成功路径

#### Scenario: 多候选消歧
- **WHEN** EVENT 小 LLM 返回两个及以上表内候选（不超过实现上限）
- **THEN** 系统 SHALL 挂带 options 的消歧 pending，选项为这些候选叶子
- **AND** MUST NOT 静默采用 Top1 执行

#### Scenario: 无候选仍无法识别
- **WHEN** EVENT 小 LLM 返回空候选列表（或无法解析出任何表内合法 id）
- **THEN** 系统 SHALL 反馈无法识别对应事件（或引导重说）
- **AND** MUST NOT 回退满血 classify

### Requirement: 确认或点选后写短说法飞轮

当用户对 EVENT 软候选确认（单候选）或从多候选中点选某一叶子后，系统 SHALL 将段核词（优先备注/口语核词抽取结果，如「午饭」）作为 document 写入事件短说法飞轮，指向所选 `event_id`。用户拒绝或取消时 MUST NOT 写入该飞轮。飞轮 document MUST NOT 使用带完整问法/时间的整句作为默认写入内容。

#### Scenario: 确认辅食后午饭可飞轮
- **WHEN** 用户确认「午饭」对应「辅食」
- **THEN** 系统 SHALL 写入短说法（核词含「午饭」或等价）→ 辅食 `event_id`
- **AND** 随后同设备再出现以「午饭」为核心的对齐时，SHALL 可被短说法向量路径硬命中（在阈值满足时），无需再次仅因同一映射走软确认

#### Scenario: 拒绝不写飞轮
- **WHEN** 用户拒绝当前软候选或取消消歧
- **THEN** 系统 MUST NOT 将该口语写入指向猜测叶的短说法飞轮
---

### Requirement: Vector metadata stores English action codes

系统写入喂养事件向量（标准条目与用户表达）时，`metadata.action` SHALL 使用英文 IntentAction 真值（`start`/`end`/`one` 或空字符串表示无动作）；MUST NOT 将「开始」「结束」「记录」写入 `metadata.action`。

#### Scenario: Standard action variants use English ids and metadata

- **WHEN** 系统为事件生成标准动作变体并写入向量库
- **THEN** 变体记录的 `metadata.action` SHALL 为 `start`、`end` 或 `one`
- **AND** 变体记录 id SHALL 使用英文动作片段（如 `std_{event_id}_start`），MUST NOT 使用「开始」等中文片段

#### Scenario: Embedding document may use Chinese surface text

- **WHEN** 系统为标准动作变体生成 embedding 文档文本
- **THEN** document 可以使用中文表面语料（例如与事件名拼接的开始/结束/记录表述）
- **AND** 该中文语料 MUST NOT 定义在 `app/shared/constants.py` 中作为协议枚举值

### Requirement: Vector match returns English action from metadata

系统从向量匹配构造意图结果时，出站 `action` SHALL 直接取自 `metadata.action`（空则默认 `one`），且写入路径已保证其为英文 IntentAction。系统 MUST NOT 实现遗留中文 action 的读路径归一化。

#### Scenario: High-confidence vector match with start variant

- **WHEN** 用户输入匹配到标准变体且该变体 `metadata.action` 为 `start`
- **THEN** 意图结果中的 `action` SHALL 为 `start`

#### Scenario: Empty metadata action defaults to one

- **WHEN** 向量匹配命中记录且 `metadata.action` 为空
- **THEN** 意图结果中的 `action` SHALL 为 `one`

### Requirement: ENV-gated one-shot standard rebuild

系统 SHALL 提供环境变量开关（默认关闭），用于一次性清除并重建所有 `source=standard` 的喂养事件向量；重建 MUST 保留 `source=user` 记录。

#### Scenario: Rebuild disabled by default

- **WHEN** 未设置重建开关或开关为 false，且向量库已有记录
- **THEN** 启动预热 MUST NOT 仅因发版而全量删除并重建 standard 条目

#### Scenario: Rebuild enabled after dictionary fetch succeeds

- **WHEN** 重建开关为 true，且系统已成功获取事件字典（叶子列表）
- **THEN** 系统 SHALL 删除现有 `source=standard` 记录并按当前英文动作编码重新写入标准条目与变体
- **AND** `source=user` 记录 SHALL 被保留

#### Scenario: Rebuild does not delete when dictionary fetch fails

- **WHEN** 重建开关为 true，但事件字典获取失败或为空
- **THEN** 系统 MUST NOT 删除现有 standard 向量
- **AND** SHALL 记录错误日志
---
---

### Requirement: 系统在喂养意图落库前询问用户确认

系统 SHALL 在识别到喂养意图后，根据置信度决定是否需要用户确认，使用LangGraph interrupt机制暂停图执行。

#### Scenario: 中等置信度需要确认
- **WHEN** 向量匹配置信度为92%
- **THEN** 系统生成确认话术
- **AND** 暂停图执行，等待用户反馈
- **AND** 返回确认请求给调用方

#### Scenario: 用户确认执行
- **WHEN** 用户回复"确认"
- **THEN** 系统继续图执行
- **AND** 返回喂养意图结果给调用方

#### Scenario: 用户否定
- **WHEN** 用户回复"取消"
- **THEN** 系统根据置信度处理（≥90%删除向量数据）
- **AND** 返回对话意图，让用户重新描述

### Requirement: 系统生成清晰的确认话术

系统 SHALL 根据意图结果生成清晰的确认话术，包含事件名称和动作描述。查记录确认 MUST 点出字典事件名（叶子或父），MUST NOT 使用「该事件」等不含名称的句子。查记录确认话术 MUST 仅在 `op=read` 时使用；MUST NOT 仅因 `action=search` 就把删除、修改或记录说成查询历史。当 `events[]` 含多项或同时含结束与开始/记录时，确认话术 MUST 逐项点出字典事件名与对应动作（结束 / 开始 / 记录），MUST NOT 仅列举名称并写成「记录以下事件」。删除确认 MUST 点出事件名与删除含义。

#### Scenario: 生成确认话术
- **WHEN** 系统识别到意图为"开始记录母乳"
- **THEN** 生成确认话术"您是要开始记录「母乳」吗？请回复「确认」或「取消」。"

#### Scenario: 生成查记录确认话术
- **WHEN** 系统识别到意图为查询「尿尿」历史且需要确认（`op=read`）
- **THEN** `confirm_message` SHALL 包含「尿尿」
- **AND** SHALL NOT 使用「该事件」代替名称

#### Scenario: 复合切换确认点出结束与开始
- **WHEN** 分类结果为结束「爬练习」并开始「坐练习」且需要确认
- **THEN** `confirm_message` SHALL 包含结束与爬练习
- **AND** SHALL 包含开始（或记录）与坐练习
- **AND** SHALL NOT 仅使用「记录以下事件：爬练习、坐练习」这类不区分动作的句子

#### Scenario: 删除不得说成查询
- **WHEN** 分类结果 `op=delete` 且事件为坐练习，即使 `action` 为 `search`
- **THEN** `confirm_message` SHALL 表达删除坐练习
- **AND** SHALL NOT 使用「是否查询「坐练习」的历史」

### Requirement: 系统支持用户反馈的两种状态

系统 SHALL 支持用户反馈的两种状态：确认（confirm）和否定（reject）。

#### Scenario: 处理确认反馈
- **WHEN** 用户反馈为"confirm"
- **THEN** 系统继续执行落库流程

#### Scenario: 处理否定反馈
- **WHEN** 用户反馈为"reject"
- **THEN** 系统取消落库流程
- **AND** 返回对话意图

### Requirement: 确认接口适配兄弟仓

系统 SHALL 调研 go_ai_talk 和 flutter_ai_talk 是否需要修改以适配 `/v1/analyze/intent/confirm` 接口。

#### Scenario: go_ai_talk 适配调研
- **WHEN** 调研 go_ai_talk 的意图分析调用逻辑
- **THEN** 检查是否需要处理 need_confirm 响应
- **AND** 检查是否需要调用 confirm 接口
- **AND** 输出适配需求文档

#### Scenario: flutter_ai_talk 适配调研
- **WHEN** 调研 flutter_ai_talk 的 UI 交互流程
- **THEN** 检查是否需要新增确认弹窗组件
- **AND** 检查是否需要处理确认/取消用户交互
- **AND** 输出适配需求文档

#### Scenario: 无需适配
- **WHEN** 调研结果显示兄弟仓无需修改
- **THEN** 记录调研结论
- **AND** 标记适配任务为完成
---

### Requirement: 用户确认后执行 MUST NOT 因 confirm_message 为 null 失败

当用户对喂养/历史意图确认请求作出肯定回复，系统继续执行落库或历史 CRUD 时，意图结果上的 `confirm_message` 若为空语义，MUST 以空字符串表示或可被归一为空字符串；系统 MUST NOT 因该字段为 JSON/`None` null 导致 Pydantic 校验失败或 HTTP 500。

#### Scenario: 确认结束睡眠后执行历史更新
- **WHEN** 首轮意图为 `op=update`、`action=end`、事件为睡眠且 `need_confirm=True`，用户随后回复「是的」并携带有效 `conversation_id`
- **THEN** 系统 SHALL 进入确认后执行路径（含历史 CRUD 或等价落库）
- **AND** MUST NOT 因 `confirm_message` 为 `None` 抛出 `ValidationError`
- **AND** 流式或非流式意图分析接口 MUST NOT 因此返回 500

#### Scenario: 叶子确认结果清确认态
- **WHEN** 确认管线构造已落地唯一叶子且不再需要确认的意图字典（如 `leaf_intent_result` 或等价）
- **THEN** `need_confirm` SHALL 为假
- **AND** `confirm_message` MUST 为可序列化的字符串（空串合法），MUST NOT 为 `None`

### Requirement: 确认话术按子项 op 与事件名生成

当 `events` 含多项或同时含结束与开始/记录时，确认话术 MUST 逐项点出字典事件名与对应操作含义（结束 / 开始或记录 / 修改 / 删除），MUST NOT 依赖顶层 `action=multi`，MUST NOT 仅列举名称并写成「记录以下事件」。

#### Scenario: 结束睡眠并开始爬练习的确认
- **WHEN** `events` 为睡眠 `op=end` 与爬练习 `op=create`
- **THEN** `confirm_message` SHALL 表达结束睡眠并开始（或记录）爬练习

### Requirement: 确认后续聊保留完整 events

用户确认后，系统 SHALL 保留 pending 中的完整 `events`（含各子项 `op`）进入执行，MUST NOT 只保留第一项，MUST NOT 用顶层 `op`/`action` 重建子项语义。

#### Scenario: 确认后执行复合项
- **WHEN** 用户对复合确认回复肯定且 conversation 有效
- **THEN** 执行路径 SHALL 看到与确认前一致的多子项 `events`
- **AND** 各子项 `op` SHALL 仍可用于 batch 组装

### Requirement: 多事件确认须点出时间与数量

当 `events` 长度大于 1 且需要用户确认时，`confirm_message` SHALL 逐项点出事件名，并在该子项存在数量或钟点时应一并读出（不得仅重复事件名而无量、无时）。系统 MUST NOT 使用只含「记录 A、记录 A 并记录 B」且完全省略毫升与钟点的文案作为多时刻喂养的唯一确认语。

#### Scenario: 三条喂养确认含量时
- **WHEN** 分类得到三条 create（含配方奶两次与母乳一次）且带数量与 start_time
- **AND** 需要确认
- **THEN** `confirm_message` SHALL 能区分三条，并体现各自数量与时间信息（或等价可读表述）

### Requirement: Record confirm messages include inferred time slots

当需要用户确认的喂养意图为记录类（`create` / `start` / `end`，含多事件中的对应子项）时，系统 SHALL 根据将落库的 `start_time` / `end_time`（Unix，Asia/Shanghai 语义）与可选 `quantity` 生成口语化 `confirm_message`。日段与相对日（今天/昨天/昨晚等）MUST 由时间戳相对「现在」反推，MUST NOT 以回放用户原话中的日段词作为确认文案的权威来源。单事件与多事件 SHALL 使用同一套槽位格式化逻辑。

#### Scenario: Instant with clock and quantity

- **WHEN** 用户意图为记录配方奶，子项带 `quantity=120` 与有效 `start_time`（例如当天早上 8 点）
- **AND** 需要确认
- **THEN** `confirm_message` SHALL 点出事件名、数量与可读时间（含反推日段或等价口语），语义接近「记录早上 8 点吃了 120 毫升配方奶」

#### Scenario: Closed interval

- **WHEN** 子项为睡眠且 `end_time` > `start_time`（例如当天 10 点到 12 点）
- **AND** 需要确认
- **THEN** `confirm_message` SHALL 读出起止时间与事件名，语义接近「记录早上 10 点到 12 点的睡眠」

#### Scenario: Start without explicit clock uses 现在

- **WHEN** 子项为开始睡觉且无有效 `start_time`（或视为「现在」阈值内）
- **AND** 需要确认
- **THEN** `confirm_message` SHALL 包含「现在」与开始语义，语义接近「现在开始睡觉」

#### Scenario: Record without time uses 现在

- **WHEN** 子项为记录洗澡且无有效时间槽
- **AND** 需要确认
- **THEN** `confirm_message` SHALL 包含「现在」与记录语义，语义接近「现在记录洗澡」

#### Scenario: Multi-event still per-item slots

- **WHEN** 需要确认且 `events` 长度大于 1，各子项带各自时间或数量
- **THEN** `confirm_message` SHALL 逐项体现各子项的时间/数量信息（与单事件同一格式化规则），MUST NOT 退回仅罗列事件名而无量、无时（在子项本有槽位时）

### Requirement: Query and delete confirm copy unchanged by this change

本能力增量 MUST NOT 要求修改查记录确认（`build_history_confirm_message` 或等价）或删除确认（`build_delete_confirm_message` 或等价）的既有句式；记录类时间口语化 MUST NOT 强制套用到查/删路径。

#### Scenario: History confirm still name-focused

- **WHEN** 查记录需要确认
- **THEN** 确认话术 SHALL 仍以查询事件名（及可选备注专名）为主，MUST NOT 仅因本增量而强制改为「现在记录…」句式

### Requirement: 冲突改选场景优先保留分类确认问句

当分类产出非空 `confirm_message`，且叶子确认 pending 因「计量语义改选近义 number 叶」或普通记录确认而创建时，系统 MUST 将该 `confirm_message` 作为用户可见确认话术（`clarify_message` / 对外 confirm_message）。仅当 `confirm_message` 为空或缺失时，系统 MAY 使用模板生成的叶子确认问句。系统 MUST NOT 在冲突改选场景用模板无条件覆盖已有的简洁 LLM 问句。

#### Scenario: 瓶喂建议问句不被模板盖掉
- **WHEN** 分类将带 quantity 的 create 改选为计量叶「瓶喂母乳」
- **AND** `confirm_message` 为简洁问句（如「您是要记录瓶喂母乳60毫升嘛？」）
- **AND** 系统创建 leaf_confirm pending
- **THEN** 用户可见确认话术 SHALL 为该 `confirm_message`（或语义等价保留）
- **AND** MUST NOT 替换成仅针对计时「母乳」的模板问句

#### Scenario: 无分类问句时回退模板
- **WHEN** 叶子确认需要话术但 `confirm_message` 为空
- **THEN** 系统 SHALL 使用既有模板生成确认问句（如「您是要…吗？」）

### Requirement: 确认前用规则覆盖事件时间再生成确认话术

当分类路径（非缓存免确认命中）即将为 CUD 叶子创建确认 pending（含单条 leaf_confirm 与多事件确认）时，系统 SHALL 先用与落库前相同的规则（`apply_time_slots_to_events` 或等价）根据用户原文覆盖 `events[]` 的时间字段（半命中时 MUST NOT 用残缺 clock 覆盖，与槽位半命中行为一致），再基于覆盖后的 `start_time`/`end_time` 与数量生成用户可见确认话术。确认话术中的口语时间 MUST 与即将落库的规则时间语义一致（允许「现在」当无可用钟点时）。

#### Scenario: 分类后确认话术使用规则盖写后的昨晚六点
- **WHEN** 用户说「昨晚6点洗澡了」且分类路径将创建记录确认
- **AND** 规则可完整解析该钟点
- **THEN** 系统 SHALL 在生成确认话术前用规则写入对应昨日 18:00（或语义等价）的时间字段
- **AND** 用户可见确认话术 SHALL 体现该时间（反推日段/钟点），MUST NOT 仅因 LLM 误填今日 06:00 而确认成早上六点

#### Scenario: 半命中确认前不覆盖残缺钟点
- **WHEN** 原文对规则为半命中
- **AND** 即将创建记录确认
- **THEN** 确认前规则覆盖 MUST NOT 用残缺 clock 改写 start/end
- **AND** 确认话术 MAY 按无可用规则钟点处理（如「现在」）或保留未被残缺规则踩掉的既有字段

### Requirement: 查史 pending 须持久化 history_mode 与 limit

创建查史相关待确认会话（含 `create_history_confirm_response` 叶子/父软确认，以及查史场景下的父消歧 pending）时，系统 MUST 将当前意图中的 `history_mode`（若为 `point` 或 `daily`）与可选 `limit` 写入 pending。用户确认或消歧选中后拼执行字段时，MUST 从 pending 回填上述字段（查父确认拼 fields 分支不得遗漏）。

#### Scenario: 查史软确认 pending 带上 daily
- **WHEN** 图后处理对 `target_type=history` 且 `need_confirm` 调用查史软确认
- **AND** 意图含 `history_mode=daily`
- **THEN** 所建 pending 的 `history_mode` SHALL 为 `daily`
- **AND** 若意图含 `limit`，pending SHALL 保留该 `limit`

#### Scenario: 确认回填不丢 mode
- **WHEN** 用户对已持久化 `history_mode=daily` 的查史 pending 确认通过
- **THEN** 交给播报/执行的意图字段 SHALL 含 `history_mode=daily`

### Requirement: number 叶 create 缺量须追问

当段级结果为 `create` 且目标叶子事件类型为 number（或等价需 quantity 的计量叶），且 quantity 为空时，系统 MUST 先向用户追问数量，MUST NOT 在数量未补齐时进入总确认或落库。

#### Scenario: 喝了配方奶无毫升
- **WHEN** 多维命中配方奶/瓶喂类 number 叶且未抽到 quantity
- **THEN** 系统 SHALL 返回数量追问
- **AND** SHALL NOT 直接生成「确认记录该事件」并落库

### Requirement: 多段确认策略 C

多段拼装完成后，系统 SHALL 先处理阻塞澄清（父消歧、缺量追问、多叶消歧）。若无阻塞且各段均为可执行叶子，系统 SHALL 直接执行（短同质可一次 batch；混 op 按执行路径拆分），MUST NOT 再用「您是要 A 并 B 吗？」类拼问等待用户肯定。仅当仍存在必须由用户选择的选项时，才保留澄清问句。

#### Scenario: 短同质直执行
- **WHEN** 两段均为 create 叶子且槽位齐全、无阻塞
- **THEN** 系统 SHALL 直接执行两段落库（或一次 batch）
- **AND** MUST NOT 先发送拼接确认问句等待「是的」

#### Scenario: 混装不拼 yes/no
- **WHEN** 拼装结果同时含 create 与 read 且均无阻塞
- **THEN** 系统 SHALL 按路径执行写库与查史（可分步执行）
- **AND** MUST NOT 用单条 yes/no 同时确认写库与查史

### Requirement: 短拼问段数上限

实现 MUST 提供可配置或常量的短拼问最大段数（默认 **3**）；超过该上限时 SHALL 走逐段确认。

#### Scenario: 四段 create 逐段
- **WHEN** 四个 create 叶子段均槽位齐全且上限为 3
- **THEN** 系统 SHALL 逐段确认（或等价不一次拼满四段）

### Requirement: 完整叶子不再默认 leaf_confirm

当单段或多段结果在阻塞澄清之后仅剩已定叶子 CRUD/查史时，系统 MUST NOT 再进入默认的 `leaf_confirm` 自由文本确认。

#### Scenario: 单段结束睡眠
- **WHEN** 单段为已定叶子结束睡眠且无阻塞
- **THEN** 响应 SHALL 为执行回执（成功或业务失败如无可结束项）
- **AND** SHALL NOT 为 `leaf_confirm` pending

### Requirement: TYPE 冷路径仅 LLM 声明时确认

当类型结果来自 TYPE 小 LLM 时，系统 SHALL 仅在模型输出 `need_confirm=true` 时向用户确认类型意图；当 `need_confirm=false` 时 MUST NOT 仅因类型来自 LLM 而强制 `leaf_confirm`。父事件消歧与 number 缺量追问等阻塞澄清不受本条取消。

#### Scenario: 高置信类型不二次确认
- **WHEN** TYPE LLM 对「睡了多久了」返回 history+read 且 `need_confirm=false`，且无其它阻塞
- **THEN** 系统 SHALL 继续查史执行路径
- **AND** MUST NOT 先问「您是要查询睡眠吗」类类型确认

#### Scenario: 模型要求确认则询问
- **WHEN** TYPE LLM 返回 `need_confirm=true`
- **THEN** 系统 SHALL 向用户确认后再采纳该类型结果（及写入 keywords）
---

### Requirement: Intent speak_history SHALL enrich in-progress-only answers with ETA

When the feeding intent `speak_history` path answers with the in-progress-only template (no completed row selected), the service SHALL attempt to load active ETAs for the device from the Go voice internal GET  
`GET /voice/internal/api/predict/active-eta?deviceNo=`  
(authenticated with the shared device-gateway internal secret header). On a successful match to the spoken history row (`historyId` from history row `id`, else `leafEventId`, else `rootEventId` via catalog).

#### Scenario: Matched ETA appended

- **WHEN** 仅进行中播报且 GET 返回匹配 leaf 的 expectEndAt（未超时）
- **THEN** 对用户文案 MUST 含「预计约」与结束时刻语义（形如「预计约 HH:mm 结束」）

#### Scenario: Overdue marker

- **WHEN** 匹配 ETA 且当前时间严格晚于 expectEndAt
- **THEN** 文案 MUST 含「 · 已超时」（或等价含「已超时」且与预计结束同句）

#### Scenario: Degrade on GET failure

- **WHEN** internal GET 失败（含鉴权失败、网络错误）
- **THEN** 播报 MUST 仍可完成，且 MUST NOT 仅因 ETA 缺失而返回错误意图结果

#### Scenario: Match by historyId then leaf

- **WHEN** ETA 项带 historyId 且与当前播报历史行 id 一致
- **THEN** MUST 使用该条 expectEndAt（优先于仅 leaf/root 匹配）
---

### Requirement: 意图分析接口

系统 SHALL 提供 `/v1/analyze/intent` HTTP POST 接口，接收自然语言文本和设备编号，返回结构化意图分析结果。该非流式端点 SHALL 与 `/v1/analyze/intent/stream` 使用同一套意图图与后处理（pending、意图缓存、分类、Python 历史 CRUD、查记录生成 `content`）。系统 SHALL NOT 在该非流式端点调用 clinic agent 或 `clinic_graph`。响应 MUST 为 `IntentResponse`（含 `content`；CRUD 时含 `op` 与 `events`）。

#### Scenario: 成功识别喂养开始意图
- **WHEN** 客户端发送 POST 请求到 `/v1/analyze/intent`，body 包含有效 `text`「开始喂奶」与 `device_no`
- **THEN** 服务返回 HTTP 200
- **AND** 响应 `target_type` 为 `feeding`（或 `op=create` 且动作为 `start`）
- **AND** `content` 为 Python 执行后的已记录类文案或确认话术（若 `need_confirm`）

#### Scenario: 成功识别单次喂养记录意图
- **WHEN** 客户端发送 POST 请求到 `/v1/analyze/intent`，body 的 `text` 为「刚才喝了120ml奶粉」
- **THEN** 服务返回 HTTP 200
- **AND** 不得仅因非流式而改写为 `conversation`/`reply` 陪伴回答

#### Scenario: 成功识别历史查询意图
- **WHEN** 客户端发送 POST 请求到 `/v1/analyze/intent`，body 的 `text` 为「今天吃了多少」
- **THEN** 服务返回 HTTP 200
- **AND** `op` 为 `read` 或 `target_type` 为 `history`
- **AND** `content` 为基于历史数据的自然语言（无记录时明确说明）

#### Scenario: 非 CRUD 闲聊
- **WHEN** 客户端发送 POST 请求到 `/v1/analyze/intent`，body 的 `text` 为「你好」
- **THEN** 服务返回 HTTP 200
- **AND** `target_type` 为 `conversation`
- **AND** SHALL NOT 调用 `clinic_graph`

#### Scenario: 失败 - 缺少必要参数
- **WHEN** 客户端发送 POST 请求到 `/v1/analyze/intent`，body 缺少 `text` 或 `device_no` 字段
- **THEN** 服务返回 HTTP 4xx，响应 body 包含错误信息

### Requirement: 智能历史数据范围判断

系统 SHALL 根据用户输入的自然语言智能判断需要拉取的历史数据范围，而非固定时间段。

#### Scenario: 判断"今天"范围
- **WHEN** 用户输入"今天吃了多少"
- **THEN** 系统判断需要拉取最近 24 小时的历史数据

#### Scenario: 判断"最近一周"范围
- **WHEN** 用户输入"最近一周的喂养情况"
- **THEN** 系统判断需要拉取最近 7 天的历史数据

#### Scenario: 判断"上次"范围
- **WHEN** 用户输入"上次喂奶是什么时候"
- **THEN** 系统判断需要拉取最近 1 条喂养记录

#### Scenario: 判断"昨天"范围
- **WHEN** 用户输入"昨天喝了多少奶粉"
- **THEN** 系统判断需要拉取昨天 00:00-24:00 的历史数据

### Requirement: 事件字典缓存

系统 SHALL 缓存事件字典列表，缓存 TTL 为 24 小时。

#### Scenario: 首次请求缓存事件字典
- **WHEN** 服务启动后首次收到意图分析请求
- **THEN** 系统从 history-service 获取事件字典并缓存

#### Scenario: 缓存命中
- **WHEN** 服务在缓存有效期内收到意图分析请求
- **THEN** 系统直接使用缓存的事件字典

#### Scenario: 缓存失效重新获取
- **WHEN** 服务在缓存过期后收到意图分析请求
- **THEN** 系统重新从 history-service 获取事件字典并更新缓存

### Requirement: 意图分析接口实现方式

意图分析接口 `/v1/analyze/intent` SHALL 使用 LangGraph `intent_graph` 编排（与 stream 冷启动同源）。SHALL NOT 直接调用 clinic agent。history 后处理 SHALL 在意图图内拉史并生成 `content`。suggest 成长建议 SHALL NOT 再作为本接口的后处理分支（改走 `/v1/clinic`）。

#### Scenario: 使用 LangGraph 编排
- **WHEN** 接收到非流式意图分析请求
- **THEN** 系统 SHALL 调用 `intent_graph` 执行意图分析流程
- **AND** SHALL NOT 使用 `call_clinic_agent` 完成本请求

#### Scenario: history 意图后处理
- **WHEN** 用户输入「今天喝了多少奶粉」，意图为查记录
- **THEN** 系统 SHALL 在意图图内拉取对应历史
- **AND** 将自然语言回答填入 `IntentResponse.content`
- **AND** SHALL NOT 调用 `clinic_graph`

#### Scenario: feeding 由 Python 执行落库
- **WHEN** 意图为喂养 create/update/delete 且无需继续确认
- **THEN** 系统 SHALL 在 Python 侧调用 history HTTP 后返回 `IntentResponse`
- **AND** SHALL NOT 把未执行的结构交给 Go 再判断写库

#### Scenario: conversation 不进 clinic
- **WHEN** 意图为 `conversation`
- **THEN** 系统 SHALL 返回分类或短回复 `content`
- **AND** SHALL NOT 调用 clinic agent

### Requirement: 系统分析用户输入的意图

系统 SHALL 分析用户输入，识别事件增删改查（含多事件）或非 CRUD 闲聊/退出，并支持流式与非流式返回。系统 SHALL NOT 在意图路径内部调用 clinic agent 获取陪伴长文。系统 MUST NOT 将字典外专名当作新事件类型创建；查记录中的字典外专名 SHALL 按已有事件备注处理。

#### Scenario: 多事件增
- **WHEN** 用户输入「没吃，睡着了」且分类为多事件 create
- **THEN** 响应 SHALL 带 `events` 列表（或确认话术列出多件）
- **AND** 高置信单事件向量 MUST NOT 单独结束为本请求唯一结果

#### Scenario: 流式请求暴露节点进度
- **WHEN** 客户端请求 `/v1/analyze/intent/stream`
- **THEN** 系统在节点执行时发送 thinking 事件
- **AND** 最终 answer 与非流式 JSON 字段语义一致

#### Scenario: 非流式请求与流式同图
- **WHEN** 客户端请求非流式 `/v1/analyze/intent`
- **THEN** 系统返回 JSON 格式结果
- **AND** 内部 SHALL 走与 stream 相同的意图图，SHALL NOT 调用 clinic agent

#### Scenario: 字典外 AD 不建新事件
- **WHEN** 用户输入「上一次什么时候吃的 AD」
- **THEN** 系统 SHALL NOT 创建名为 AD 的事件类型
- **AND** SHALL 走查记录确认（候选为字典中的营养品等）或说明无法确定事件

### Requirement: 复合切换句须拆成多子项且各带动作

当用户一句话同时表达停止一件已有事件并开始或记录另一件已有事件时，意图分析结果 SHALL 在 `events` 中给出至少两个子项，停止项 `action` MUST 为 `end`，另一项 `action` MUST 为 `start` 或 `one`，且 MUST 使用事件字典中的叶子 id。系统 MUST NOT 将此类句子分类为单事件 create。

#### Scenario: 现在不爬了改坐了
- **WHEN** 客户端发送意图请求，`text` 为「现在不爬了，改坐了」，且字典含爬练习与坐练习
- **THEN** 响应（或待确认的意图）SHALL 含 `events` 两项以上
- **AND** 其中一项 SHALL 为爬练习且 `action=end`
- **AND** 另一项 SHALL 为坐练习且 `action` 为 `start` 或 `one`

### Requirement: 删除最近一次记录不得分类为查记录

当用户要去掉某件已有事件最近一次记录时，意图分析结果 `op` SHALL 为 `delete`，MUST NOT 为 `read`。系统 MUST NOT 用匹配「上一次」的本地规则把该句定为查询。

#### Scenario: 删除上一次坐练习
- **WHEN** 客户端发送意图请求，`text` 为「删除上一次坐练习的记录」，且字典含坐练习
- **THEN** 响应或待确认意图的 `op` SHALL 为 `delete`
- **AND** SHALL NOT 为 `read`
- **AND** 确认话术若需要确认 SHALL 表达删除而非查询历史

### Requirement: 分类产出以 events 子项表达涉事件意图

`classify_intent`（及等价分类）在识别喂养增删改结束或查记录时，SHALL 产出非空 `events[]`，每项含字典叶子（或可解析的名称槽）与子项 `op`。分类结果 MUST NOT 依赖顶层 `op` 或顶层 `action` 表达 CRUD、读或多事件。闲聊与退出 SHALL 以 `target_type`（及 `content`）表达，不必填充 `events`。

#### Scenario: 复合切换分类
- **WHEN** 用户说结束一件计时并开始另一件计时
- **THEN** 分类结果 `events` SHALL 含 `op=end` 与 `op=create` 两项
- **AND** 响应 MUST NOT 要求顶层 `action=multi` 才成立

#### Scenario: 查记录分类
- **WHEN** 用户查询某叶子历史
- **THEN** `target_type` SHALL 为 `history`（或等价）
- **AND** `events` SHALL 含至少一项 `op=read` 且带事件标识与时间窗字段（可估算）

#### Scenario: 结束不是 update
- **WHEN** 用户仅结束进行中计时
- **THEN** 对应子项 `op` SHALL 为 `end`
- **AND** MUST NOT 将结束语义标为 `update`

### Requirement: 分类输出 ignore_time_range 并由 LLM 判定上一次

意图分类结果中，每个 `events[]` 子项 SHALL 可包含布尔字段 `ignore_time_range`（缺省 false）。当 `op=read` 且用户语义为「上一次 / 上次 / 最近一次」等不依赖具体日历区间的点查时，分类模型 MUST 将该子项 `ignore_time_range` 设为 true；当用户给出明确日期、今天/昨天/本周等区间或汇总范围时，MUST 设为 false（或不写）并填写对应 unix 时间窗。分类提示词 MUST 说明该字段含义与极性。`IntentEventItem`（或等价 schema）MUST 保留该字段，MUST NOT 因 `extra=ignore` 丢弃模型输出。

#### Scenario: 上一次语义输出 true

- **WHEN** 用户输入「上一次睡觉是什么时候」且分类成功
- **THEN** 对应 `op=read` 子项的 `ignore_time_range` MUST 为 true

#### Scenario: 今天语义输出 false 并带窗

- **WHEN** 用户输入「今天拉了几次」且分类成功
- **THEN** 对应 `op=read` 子项的 `ignore_time_range` MUST 为 false 或缺省
- **AND** 该子项 MUST 带有表示「今天」的 unix `start_time`/`end_time`

### Requirement: 同叶多时刻喂养拆成多条 create

当用户一句话中陈述多次喂养（含不同钟点与/或数量，事件可为同一字典叶子或不同叶子）时，意图分类 SHALL 输出多条 `events[]`，每条 `op=create`（瞬时喂养一般为 `action=one`），并为其填写对应的 `quantity` 与 `start_time`（Unix 秒，Asia/Shanghai 语义）。系统 MUST 允许同一 `event_id` 在同一轮 `events` 中出现多次。系统 MUST NOT 将多次喂养默默合并为一条并用当前时间落库。

#### Scenario: 三时刻配方奶与母乳
- **WHEN** 用户输入「记录今天5点吃了120配方奶，7点吃了150，8点吃了60毫升母乳」且走分类路径
- **THEN** `events` 长度 SHALL 为 3
- **AND** 其中两条可为同一配方奶 `event_id`（数量 120 与 150，start_time 分别对应今日 5 点与 7 点）
- **AND** 一条为母乳（数量 60，start_time 对应今日 8 点）

### Requirement: create 提示词允许填写 start_time

分类 system 提示 MUST 说明：`events[].start_time` / `end_time` 不仅用于 `op=read`，在用户说出具体钟点的 create 时也须填写；瞬时 create 的 `end_time` 可与 `start_time` 相同。

#### Scenario: 提示约束存在
- **WHEN** 维护或加载意图分类 system 提示
- **THEN** 文案 SHALL 含 create 场景填写钟点时间的说明
- **AND** SHALL 含「一句多次喂养对应多条 events」的说明或等价示例

### Requirement: 分类提示区分开表与闭合补记

意图分类 system 提示 MUST 说明：计时叶子在用户给出「时长」或「从某点到某点」时，create 须填写 `start_time` 与 `end_time`（闭合）；仅「开始/正在」且无时长、无结束点时 `end_time` 为 0 或不填以开表。

#### Scenario: 提示含闭合补记约定
- **WHEN** 加载意图分类 system 提示
- **THEN** 文案 SHALL 含计时闭合补记与开表的区分说明（或等价示例）

### Requirement: 计量语义与计时叶子冲突时改选近义计量叶

当意图分类（LLM）识别到用户表达了数量 `quantity`（如毫升），且按口语名称会落到或倾向于字典中 `type=time` 的叶子时，分类 MUST 在可用事件表中判断是否存在语义近义的 `type=number` 叶子。若存在，该子项的 `event_id` 与 `event_name` MUST 填写该计量叶子（不得编造表外 id），MUST NOT 将带 `quantity` 的 create 目标直接定为该计时叶子。近义关系由模型根据表内名称与 type 判断。当用户表达的是时长（如「N分钟」）而非 `quantity` 时，本 Requirement MUST NOT 强制改选计量叶。当表内不存在近义 `number` 叶时，系统 MAY 保持计时叶并按既有确认路径处理，MUST NOT 编造事件。

#### Scenario: 六十毫升母乳改选瓶喂母乳
- **WHEN** 事件表含计时叶「母乳」与计量叶「瓶喂母乳」（或语义等价近义计量叶）
- **AND** 用户说「记录60毫升母乳」（或语义等价）
- **AND** 走意图分类 LLM 路径（非缓存免确认命中）
- **THEN** 分类结果中对应 create 子项 SHALL 使用计量叶「瓶喂母乳」（或表内该近义 number 叶）的 id 与名称
- **AND** MUST NOT 以计时叶「母乳」作为该带 quantity 的 create 目标
- **AND** `quantity` SHALL 为 60（或语义等价）

#### Scenario: 母乳十分钟仍走计时
- **WHEN** 用户说「母乳10分钟」且未表达毫升等 quantity
- **THEN** 分类 MAY 使用计时叶「母乳」并按计时闭合/开表语义处理
- **AND** MUST NOT 仅因本 Requirement 改选计量叶

### Requirement: 冲突改选须给出简洁确认问句

当分类因上一 Requirement 将目标改选为近义 `number` 叶时，分类产出的 `confirm_message` MUST 为简洁中文确认问句，明确点出该计量叶名称与数量（若有），语义接近「您是要记录{计量叶名}{quantity}毫升嘛？」。`confirm_message` MUST 力求简洁，禁止冗长解释或多选项列表。内部思考（reasoning）MUST 使用中文，并体现对叶子 type 与近义计量叶的核对。

#### Scenario: 确认问句建议瓶喂毫升
- **WHEN** 分类已将「60毫升母乳」改选为「瓶喂母乳」且 quantity=60
- **THEN** `confirm_message` SHALL 简洁询问是否记录瓶喂母乳 60 毫升（或语义等价短句）
- **AND** MUST NOT 仅输出对计时「母乳」的确认问句

### Requirement: 分类前注入规则预解析时间

当走意图分类 LLM 路径时，系统 SHALL 在构建分类 system 提示前，用规则从用户原文抽取钟点与时长（复用既有 clock/duration 抽取），并将结果以简短块注入提示（与进行中计时摘要一并出现于动态 extra）。注入内容 MUST 至少在可解析时包含：匹配原文片段、对应 Unix 秒（Asia/Shanghai）、可选时长秒数；若判定为半命中（有 clock 仍有未消费日/段残留），MUST 标明 partial/不完整，且 MUST NOT 要求模型采用残缺单点作为唯一权威。注入为软参考：模型可参考填写 `start_time`/`end_time`，最终时间权威由确认前规则覆盖（见用户确认相关能力）。无规则钟点时，注入 MUST 明示无预解析钟点，MUST NOT 编造钟点。

#### Scenario: 昨晚六点预解析进入分类提示
- **WHEN** 用户原文含可规则解析的「昨晚6点」（或语义等价）
- **AND** 系统构建 classify system 提示
- **THEN** extra（或等价动态段）SHALL 含该钟点的预解析 unix（对应昨日 18:00 Asia/Shanghai 或语义等价）
- **AND** SHALL 含可关联的原文片段（如「昨晚6点」）

#### Scenario: 半命中预解析标明不完整
- **WHEN** 规则抽到 clock 但存在未消费日/段时间残留（半命中）
- **AND** 构建 classify 提示
- **THEN** 预解析块 SHALL 标明 partial/不完整
- **AND** MUST NOT 仅以残缺「今日 N 点」作为强制采用值

### Requirement: 分类时间提示瘦身与禁止逐步推算 Unix

意图分类 system 提示 MUST 避免冗长的「由口语逐步换算为 Unix」教学（如大段日段换算步骤、无钟点时长手算长文），改为引导：有非 partial 预解析时优先采用其 unix；内部思考（reasoning）MUST 使用中文，且 MUST NOT 逐步推算 Unix 时间戳。提示仍 MUST 保留 `start_time`/`end_time` 字段语义、计时开表与闭合补记的区分、`ignore_time_range`、以及多事件各自带时间等必要约束。

#### Scenario: 有预解析时提示要求优先采用而非手算
- **WHEN** 分类 system 提示已包含非 partial 预解析钟点
- **THEN** 提示条文 SHALL 要求优先采用预解析 unix（或语义等价）
- **AND** SHALL 约束 reasoning 不要逐步推算 Unix

### Requirement: 分类须产出查史模式 history_mode

当 `target_type` 为 `history` 且 `events` 含 `op=read` 时，分类产出 MUST 包含顶层 `history_mode`，取值仅为 `point` 或 `daily`。系统提示 MUST 约束选用规则：点查「上次/上一次/最近一次」等用 `point` 且相关子项 `ignore_time_range=true`；区段内次数、合计、日清单、相邻日事实对比等用 `daily`，子项 `ignore_time_range=false` 并填写对应时间窗。`feeding` CRUD 场景 `history_mode` 可空或不写。

#### Scenario: 今天几次走 daily
- **WHEN** 用户问「今天喂了几次母乳」（或语义等价的区间次数）
- **AND** 走意图分类
- **THEN** 分类结果 SHALL 为 `target_type=history` 且含 read 子项
- **AND** `history_mode` SHALL 为 `daily`
- **AND** 该 read 子项 `ignore_time_range` SHALL 为 false 并带今日时间窗（或语义等价）

#### Scenario: 上次走 point
- **WHEN** 用户问「上次换尿布是什么时候」
- **AND** 走意图分类
- **THEN** `history_mode` SHALL 为 `point`
- **AND** 相关 read 子项 `ignore_time_range` SHALL 为 true

### Requirement: 养育建议与最近怎么样不走装懂查史

当用户表达养育建议、是否正常、怎么办，或含糊的「最近怎么样」等应归喂养建议（clinic）的语义时，意图分类 MUST NOT 将其分类为依赖历史装建议的 `history` 成功路径；MUST 使用 `target_type=conversation`（events 为空），并给出简短中文引导（指向喂养建议/clinic 能力）。MUST NOT 编造趋势结论或医疗建议。

#### Scenario: 最近怎么样归 conversation
- **WHEN** 用户说「最近怎么样」或语义等价的含糊近况询问（非明确「今天几次/昨天奶量」等事实区段问）
- **AND** 走意图分类
- **THEN** `target_type` SHALL 为 `conversation`
- **AND** `events` SHALL 为空
- **AND** `content` SHALL 引导用户使用喂养建议（clinic）类能力（简洁中文）

#### Scenario: 够不够吃归 conversation
- **WHEN** 用户问「宝宝奶够不够吃」或「这样正常吗」类建议语义
- **THEN** 分类 SHALL 为 `conversation` 并引导 clinic
- **AND** MUST NOT 仅用 point 查史冒充建议答案
---

### Requirement: One intent graph per device at a time

When a feeding intent analyze request arrives for a `device_no`, if that device already has an in-flight intent run (busy), the system MUST NOT start a second intent graph for that request. The new utterance MUST be appended to the device barge-in buffer. If the device is not busy, the system MUST mark busy and run the intent graph on that request’s text as the anchor utterance.

#### Scenario: Second POST while busy buffers only

- **WHEN** device D 已有意图图在跑，再次 POST 意图分析且 text 为 B
- **THEN** 系统 MUST 将 B 写入 D 的插话缓冲
- **AND** MUST NOT 为该请求再启动一张意图图

#### Scenario: Idle POST starts run

- **WHEN** device D 无进行中意图图
- **THEN** 系统 MUST 以本次 text 为锚点启动意图图并置 busy

### Requirement: Busy follow-up requests SHALL await round completion

A request that finds the device busy MUST wait (hang) until the in-flight round finishes, including any agent_miss-driven concatenate re-runs started for that round, before returning. The hanging request MUST NOT stream a separate thinking bubble sequence. The owner (busy-holding) connection SHALL carry the full SSE thinking and final answer for the round. After completion, hanging requests MAY receive the same final answer snapshot or a lightweight merged-handled response.

#### Scenario: Hanging waiter gets no second thinking track

- **WHEN** busy 期间第二次 stream 请求挂起
- **THEN** 该挂起连接 MUST NOT 独立推送一套完整 thinking 流程
- **AND** 占坑连接 MUST 仍可推送本轮（含重跑）的 thinking 与终答

### Requirement: Agent-miss SHALL concatenate buffer and re-run up to five times

When the in-flight run finishes with a final failure that matches the existing agent_miss predicate (`infer_miss_fail_kind` / equivalent: event unresolved, other unsupported, predict uncertain with 估不准/暂时无法, segment unclear phrases), and the buffer is non-empty, the system MUST concatenate the anchor utterance with all buffered utterances in order into one text, MUST clear the buffer immediately after forming that text, and MUST re-run intent analysis on the concatenated.

#### Scenario: Miss with buffer concatenates once

- **WHEN** 本轮终答命中 agent_miss 且缓冲含后续语句
- **THEN** 系统 MUST 全量拼接锚点与缓冲后清缓冲并重跑
- **AND** 重跑计数 SHALL 受最多 5 轮限制

#### Scenario: Data-too-few does not concatenate

- **WHEN** 终答为「数据量太少，无法预测」类且未命中 agent_miss 其它规则
- **THEN** 系统 MUST NOT 仅因此拼接缓冲重跑
- **AND** MUST 丢弃缓冲并结束本轮（释放 busy）

### Requirement: Successful or confirm outcomes discard buffer

When the run ends with a successful user-facing answer, or enters confirmation / disambiguation (`need_confirm`, options, or confirm_type), the system MUST discard the device barge-in buffer and MUST NOT concatenate for re-run solely due to buffered mid-thinking utterances.

#### Scenario: Confirm discards barge buffer

- **WHEN** 本轮进入需确认或消歧
- **THEN** 系统 MUST 清空该 device 插话缓冲
- **AND** MUST NOT 将缓冲拼进确认前的原文重跑

### Requirement: Buffer MUST clear on end, re-run start, error, and TTL

The device barge-in buffer MUST be cleared when the intent run completes normally (success, confirm, miss finalize after concat scheduling, or terminal miss without re-run), when a concatenate re-run starts, and when the run fails with an unhandled exception. Buffered state MUST also expire automatically after 10 minutes TTL to prevent stuck state.

#### Scenario: Exception clears buffer

- **WHEN** 意图处理过程抛出未恢复异常
- **THEN** 系统 MUST 清空该 device 缓冲并释放 busy

#### Scenario: Ten-minute TTL

- **WHEN** 缓冲或 busy 状态超过 10 分钟未按业务路径清除
- **THEN** 系统 MUST 允许该状态因 TTL 失效，使后续请求可重新占坑
---

### Requirement: 使用 RunnableConfig 传递 thread_id

意图分析的 `ainvoke` / `astream` SHALL 通过 `config={"configurable": {"thread_id": <id>}}` 传递检查点线程 ID，不得使用顶层关键字参数 `thread_id=`。

#### Scenario: 非流式调用不因 thread_id 崩溃
- **WHEN** 客户端调用意图分析非流式接口且图已编译带 checkpointer
- **THEN** 图执行 SHALL NOT 抛出 `unexpected keyword argument 'thread_id'`
- **AND** 检查点 SHALL 关联到该 thread_id

#### Scenario: 流式调用同样使用 config
- **WHEN** 客户端调用意图分析流式接口
- **THEN** `astream` SHALL 使用相同的 `configurable.thread_id` 形式

### Requirement: MemorySaver 检查点

意图图 SHALL 使用 `MemorySaver` 作为 checkpointer 编译，使 `interrupt()` 能够按 thread_id 保存与恢复状态。

#### Scenario: 中断后状态可恢复
- **WHEN** `prepare_confirm` 调用 `interrupt(...)` 且传入有效 thread_id
- **THEN** 图执行 SHALL 暂停
- **AND** 使用同一 thread_id 的 `Command(resume=...)` SHALL 能从中断点继续

### Requirement: Confirm 使用 Command resume

确认反馈接口 SHALL 使用 `ainvoke(Command(resume=user_feedback), config={"configurable": {"thread_id": conversation_id}})` 恢复图，不得调用不存在的 `intent_graph.confirm_intent` 方法。

#### Scenario: 用户确认后继续执行
- **WHEN** 客户端提交 `conversation_id` 与 `user_feedback=confirm`（或等价确认值）
- **THEN** 图 SHALL 从 `prepare_confirm` 恢复并进入 `handle_feedback`
- **AND** 飞轮或清理逻辑 SHALL 按反馈执行

#### Scenario: 用户拒绝后继续执行
- **WHEN** 客户端提交拒绝反馈
- **THEN** `handle_feedback` SHALL 执行拒绝路径
- **AND** 图 SHALL 正常结束并返回意图结果

### Requirement: 真实确认节点接线

意图图 SHALL 注册 `nodes/prepare_confirm.py` 与 `nodes/handle_feedback.py`，边为 `prepare_confirm → handle_feedback → END`，不得使用图内无 interrupt 的 stub 节点作为确认实现。

#### Scenario: 中断载荷含确认信息
- **WHEN** 进入真实 `prepare_confirm` 并触发 interrupt
- **THEN** 返回状态的 `__interrupt__`（或路由提取结果）SHALL 包含 `need_confirm`、`confirm_message`、`conversation_id`
---
---

### Requirement: 顶层意图轨须为 CRUD 与 exit/other

系统 SHALL 以段级意图轨区分 `create`、`read`、`update`、`delete`、`exit`、`other`（对应 C/R/U/D/exit/other）。系统 MUST NOT 再以 `feeding`/`history`/`predict`/`conversation`/`suggest` 作为主路由枚举。非喂养 CRUD 且非 exit 的段 SHALL 归为 `other`。

#### Scenario: 记录类进 create
- **WHEN** 用户段意为新记一条喂养事件（如「睡着了」「吃了 120 奶」）
- **THEN** 该段意图轨 SHALL 为 `create`

#### Scenario: 查问类进 read
- **WHEN** 用户段意为查询已发生或预测类问答（如「睡了多久了」「还有多久醒来」）
- **THEN** 该段意图轨 SHALL 为 `read`

#### Scenario: 非喂养进 other
- **WHEN** 用户段既非喂养 C/R/U/D 也非退出
- **THEN** 意图轨 SHALL 为 `other`
- **AND** 回复 SHALL 表明暂不支持
- **AND** MUST NOT 因此结束会话（不同于 exit）

### Requirement: 复合句段循环与统一汇总

系统 SHALL 将复合句拆为段后逐段执行对应 CRUD 轨。任一段的失败或需追问 MUST NOT 阻断后续段的处理。全部段处理完成后，系统 SHALL 在一次回复中汇总各段结果与待补充信息。

#### Scenario: 一段需追问另一段成功
- **WHEN** 复合句含两段，一段 create 成功，一段缺量需追问
- **THEN** 最终回复 SHALL 同时包含成功结果说明与缺量追问
- **AND** MUST NOT 因追问而跳过已成功段的执行

### Requirement: end 语义归 update 轨

计时结束类说法（如「睡醒了」）SHALL 归入 `update` 轨：系统 SHALL 在时间窗内查找对应事件「仅有 start、无有效 end」的进行中记录；若存在则更新该记录（补 end）；若不存在，系统 SHALL 将该段转入 `create` 轨逻辑。

#### Scenario: 有进行中则更新
- **WHEN** 用户说睡醒了且存在未结束的睡眠进行中记录
- **THEN** 系统 SHALL 对该记录执行更新补 end

#### Scenario: 无进行中则转 create
- **WHEN** 用户说睡醒了但不存在未结束的对应进行中记录
- **THEN** 系统 SHALL 转入 create 逻辑并按事件叶子类型决定落库形态

### Requirement: 转 create 后按叶子类型落库或追问

当段从 update·end 转入 create，或本即为 create 时，系统 SHALL 按事件叶子 `one|number|time` 选择形态：`one`→create+one；`number`→create+number（无量线索则追问）；`time`→须具备可闭合的 start 与 end，否则 SHALL 向用户追问起止，MUST NOT 臆造闭合区间。

#### Scenario: time 无闭合则追问
- **WHEN** create 轨事件为 time 叶且无法得到闭合 start/end
- **THEN** 该段结果 SHALL 为需补充时间信息
- **AND** MUST NOT 写入无闭合的虚假 time 区间

### Requirement: 一期写库仍可走 batch

一期实现中，create/update/delete 分轨编排完成后，系统 MAY 继续通过 Go `event/batch`（或等价打包接口）提交。系统 MUST 在分轨语义上区分 C/U/D，不得因 batch 外形而恢复顶层 feeding/history/predict 混淆。

#### Scenario: update 经 batch 提交
- **WHEN** update 轨已定位 historyId 并完成字段组装
- **THEN** 一期 MAY 经 batch 提交该更新
- **AND** 业务语义 SHALL 仍为更新指定记录
---

### Requirement: TYPE 维规则 miss 后小 LLM 兜底

当段类型维无可用句级 `target_type`，且类型关键字向量库未命中时，系统 SHALL 调用 TYPE 小 LLM（提示词常量落在 `prompts/system.py`）。输出 MUST 落在约定枚举（`feeding|history|conversation|exit` 及可选 `op`/`history_mode`），并 MUST 含布尔 `need_confirm` 与字符串数组 `keywords`。调用 MUST 经 SSE 真流式并透出中文 reasoning。调用后 MUST NOT 写入 `rule_gap`（类型飞轮自更新）。MUST NOT 借本调用输出完整多 events 落库 JSON。MUST NOT 因弱喂养词短路而跳过本调用。

#### Scenario: 类型库未命中走 TYPE LLM
- **WHEN** 单段输入类型关键字库未命中，且无句级 history/feeding 上下文
- **THEN** 系统 SHALL 调用 TYPE 小 LLM 得到枚举内类型与 `need_confirm`、`keywords`
- **AND** MUST NOT 因此写入 `dimension=type` 的规则缺口

### Requirement: EVENT 维阶梯末小 LLM 兜底

当段 EVENT 维经词典名、`extra_names`、短说法向量与 Go 备注反查仍未得到唯一 `event_id` 时，系统 SHALL 调用 EVENT 小 LLM：注入字典叶子候选，输出表内 `candidates`（0..N 条，每项含表内 `event_id`/`event_name`；实现可设上限如 3）。MUST 禁止编造 id；MUST 禁止新建事件类型。有 ≥1 条合法表内候选时，系统 SHALL 进入软确认或消歧（见 `event-soft-candidate-confirm`），MUST NOT 将候选静默定为最终事件并执行。候选为空时 SHALL 引导重说或无法识别，MUST NOT 回退满血 classify。提示词 MUST NOT 再以「禁止猜营养品」或「专名无把握必须空」禁止模型给出表内软候选；专名升格若发生 MUST 仅作为待确认候选。调用 MUST 经 SSE 真流式并透出中文 reasoning（对外 SSE 路径）。

#### Scenario: 睡着了对齐睡觉
- **WHEN** 用户段为「睡着了」，词典/extra_names/向量/Go 反查均未定事件，字典含叶子「睡觉」或「睡眠」
- **THEN** EVENT 小 LLM SHALL 选出表内睡觉或睡眠对应候选
- **AND** 系统 SHALL 继续拼装确认或执行路径（高置信唯一表内口语对齐时可按既有硬采用策略），MUST NOT 仅返回「无法识别对应的事件「睡着」」

#### Scenario: 专名可软候选须确认
- **WHEN** 段核心词为字典外专名（如 AD），且 Go 反查零命中，EVENT 小 LLM 将表内「营养品」列入候选
- **THEN** 系统 SHALL 对该候选走确认或消歧，MUST NOT 静默定为营养品并落库或播报
- **AND** MUST NOT 因「禁止猜营养品」类提示而强制跳过软候选、直接无法识别（若模型给出了合法表内候选）

#### Scenario: 午饭表内软候选
- **WHEN** 段含「午饭」等口语，梯子未硬命中，字典含「辅食」等近义叶
- **THEN** EVENT 小 LLM SHALL 可输出「辅食」等表内候选
- **AND** 系统 SHALL 进入软确认或消歧，而非仅因禁止猜测而硬空失败

### Requirement: TIME 维半命中或规则 miss 后小 LLM 兜底

当时间维出现半命中（已抽 clock 仍有未消费日/段残留）或有时间线索但规则未能产出可用 unix 时，系统 MUST NOT 用残缺规则时间免确认落库；SHALL 弃权该次规则时间后调用 TIME 小 LLM 解析 `start_time`/`end_time`（可声明无法解析）。调用 MUST 写 `rule_gap` 且 `llm_used=true`（供 Hub 整理 TIME 规则）。LLM 失败或无法解析时 SHALL 保持时间为空/0，MUST NOT 回退满血 classify。

#### Scenario: 昨晚六点半命中
- **WHEN** 段含「昨晚6点」类表述，规则只吃到钟点仍残留「昨晚」
- **THEN** 系统 SHALL 弃权该残缺规则时间并调用 TIME 小 LLM
- **AND** 缺口记录 SHALL 含 `dimension=time` 与 `llm_used=true`

### Requirement: QTY 维规则抽空但有量线索时小 LLM 兜底

当段文本存在数量线索但规则抽取结果为空时，系统 SHALL 调用 QTY 小 LLM 产出 `quantity`（可为 null）。若完全无数量线索且事件为 number 叶 create，系统 SHALL 走缺量追问，MUST NOT 调用 QTY LLM 臆造毫升数。调用 QTY LLM 时 MUST 写 `rule_gap` 且 `llm_used=true`。缺量追问本身 MUST NOT 写入规则缺口（或等价不得出现在 Hub 默认 TIME/QTY LLM 缺口列表）。

#### Scenario: 规则未吃到的数量口语
- **WHEN** 段含数量口语而规则抽取为空，且非「完全无量线索」
- **THEN** 系统 SHALL 调用 QTY 小 LLM 尝试填充 `quantity`
- **AND** 缺口记录 SHALL 含 `dimension=quantity` 与 `llm_used=true`

#### Scenario: 无量线索仍追问
- **WHEN** number 叶 create 且段内无任何数量线索
- **THEN** 系统 SHALL 触发缺量追问
- **AND** MUST NOT 仅靠 QTY LLM 编造数量以跳过追问
- **AND** MUST NOT 因缺量追问向 Hub 默认缺口列表灌入噪音条目

### Requirement: SHAPE 纳入维级小 LLM 兜底族

系统 SHALL 将 SHAPE（计时开/关/补记）与 TYPE / EVENT / TIME / QTY 一并视为可按需调用的段维小 LLM 兜底能力。MUST NOT 因早期「SHAPE 仅推导」实现而拒绝在计时叶暧昧时调用 SHAPE 小 LLM。SHAPE 调用仍 MUST 遵守窄契约，MUST NOT 恢复满血多 events 分类。

#### Scenario: 五维均可兜底
- **WHEN** 计时叶形态规则无法裁定 start/end
- **THEN** 系统 SHALL 允许调用 SHAPE 小 LLM
- **AND** SHALL NOT 要求回退满血 classify 才能结束「睡醒了」类说法
---

### Requirement: Local rules run before flywheel on each dimension

操作轨、查记录或预测、预测格子、事件、备注、数量、时间、定位，MUST 先走本地规则。规则命中时系统 MUST NOT 再查该维飞轮，也 MUST NOT 调用该维小模型。规则未命中时 MUST 保持现有飞轮再到小模型的顺序。

#### Scenario: Predict amount is not a history read

- **WHEN** 用户说「这次要吃多少」且事件可定
- **THEN** 本地规则 MUST 将其判为预测用量
- **AND** MUST NOT 判成查记录

#### Scenario: Past quantity stays a history read

- **WHEN** 用户说「吃了多少配方奶」
- **THEN** 本地规则 MUST 将其判为查记录
- **AND** MUST NOT 判成预测用量

#### Scenario: Rule miss still reaches flywheel

- **WHEN** 某一维本地规则没有命中
- **THEN** 系统 MUST 继续该维既有飞轮与小模型路径
---

### Requirement: 维判定统一方法

系统 SHALL 对每个意图飞轮维提供显式解析入口，并按固定顺序判定：可选强规则/词典 → 整段飞轮命中则采用并跳过本维 LLM → 否则维小 LLM → 成功则以段整句原文为 document 回写该维飞轮。缺槽或解析失败时 SHALL 进入澄清/追问，且 MUST NOT 写入该维飞轮。

#### Scenario: 飞轮命中跳过维 LLM
- **WHEN** 段原文命中某维整段飞轮且 payload 合法
- **THEN** 系统 SHALL 采用该 payload
- **AND** MUST NOT 为此维再调用对应小 LLM

#### Scenario: 冷路径成功整段回写
- **WHEN** 某维飞轮未命中且维小 LLM 产出合法结果并被采用
- **THEN** 系统 SHALL 以该段完整原文作为 document 写入该维飞轮

### Requirement: 缺层须具备同构 resolve

系统 SHALL 为 R·predict（channel + time_answer）与 U/D 定位策略提供与其它飞轮维同构的 `resolve` 路径（整段飞轮 → LLM → 整段回写）。定位策略 payload MUST NOT 持久化设备相关 historyId。

#### Scenario: 预测两维飞轮热路径
- **WHEN** 段已判定为 read 且 read_source=predict，且预测飞轮命中合法 channel 与 time_answer
- **THEN** 系统 SHALL 采用该两维
- **AND** MUST NOT 仅为补齐该两维再调用预测维小 LLM

### Requirement: 定轨禁止查史词表短路

系统 MUST NOT 仅因原文含「什么时候」或 `infer_expected_history_mode` 返回 point|daily，而将段强制判定为 read 且 read_source=record。`record|predict` MUST 由 OP 整段飞轮、R·source 飞轮或 OP 小 LLM 判定。

#### Scenario: 下一次什么时候不因词表进 record
- **WHEN** 用户段为「下一次喂养是什么时候」且无 read_source=record 的合法整段飞轮命中
- **THEN** 系统 MUST NOT 仅因含「什么时候」直接采用 read+record
- **AND** SHALL 继续走 source/predict 飞轮或 OP 小 LLM 判定

### Requirement: 有效本地规则可保留

系统 MAY 保留高精度本地规则用于 exit、delete、计时结束（如睡醒→update/end）。在 read_source 已确定为 record 之后，系统 MAY 使用 `infer_expected_history_mode` 仅填充 history_mode（point|daily），MUST NOT 用该推断改写 read_source。

#### Scenario: record 已定后可填 history_mode
- **WHEN** 飞轮或 OP LLM 已判定 read_source=record
- **AND** 原文含「上次」
- **THEN** 系统 MAY 将 history_mode 设为 point
- **AND** MUST NOT 将 read_source 改为 predict

### Requirement: 时间维同构 resolve（相对配方）

系统 SHALL 为时间维提供与其它飞轮维同构的解析入口，顺序为：本地规则 → 整段时间飞轮（相对配方物化）→ TIME 小 LLM → 成功且配方合法则以段整句回写。缺槽或解析失败 MUST NOT 写入时间飞轮。时间维 MUST NOT 因「其它维飞轮已命中」而跳过规则不足且无线索飞轮命中时的 TIME LLM。

#### Scenario: 时间飞轮命中跳过 TIME LLM
- **WHEN** 段原文命中时间飞轮且相对配方合法并物化成功
- **THEN** 系统 SHALL 采用物化后的起止时间
- **AND** MUST NOT 为此再调用 TIME 小 LLM

#### Scenario: 其它维命中不替代时间
- **WHEN** OP/数量等飞轮均已命中但时间规则未覆盖、时间飞轮未命中且存在时间线索
- **THEN** 系统 MAY 调用 TIME 小 LLM
- **AND** MUST 写入时间维 rule_gap（若调用了 LLM）
---

### Requirement: 拼装完整且无阻塞时直接执行

当段多维（或等价拼装）产出 feeding/history 意图，且全部相关事件已定 `event_id`、无 number 缺量、无父消歧/多叶消歧等待用户选择时，系统 SHALL 直接进入批量落库或模板查史执行路径，MUST NOT 再创建 `leaf_confirm` 或向用户发出「您是要…吗？」类二次确认问句。

#### Scenario: 睡醒了直结束
- **WHEN** 用户输入「睡醒了」且拼装为睡眠 `op=end`（或等价结束计时）且无阻塞澄清
- **THEN** 系统 SHALL 直接调用结束计时落库（或等价 batch）
- **AND** MUST NOT 先返回「您是要现在结束「睡眠」吗？」并等待肯定答复

#### Scenario: 记奶有量直落库
- **WHEN** 用户输入「吃了120奶」且拼装为 number 叶 create 且 quantity=120
- **THEN** 系统 SHALL 直接落库
- **AND** MUST NOT 要求用户再确认一次

### Requirement: 阻塞澄清仍须用户交互

当存在父事件消歧、number 叶缺量追问、或备注/别名多叶消歧时，系统 MUST 先完成该澄清，MUST NOT 在澄清完成前直接落库或正式拉史。

#### Scenario: 缺量仍追问
- **WHEN** number 叶 create 且 quantity 为空
- **THEN** 系统 SHALL 追问数量
- **AND** SHALL NOT 直接落库

#### Scenario: 父消歧仍问
- **WHEN** create 命中父事件
- **THEN** 系统 SHALL 发起子选项消歧
- **AND** SHALL NOT 跳过消歧直接落库

### Requirement: 维级 LLM 命中不单独强制确认

系统 MUST NOT 仅因 `match_source` 为 llm（或事件/形态小 LLM 参与拼装）而强制进入 `leaf_confirm`。是否确认仅取决于是否存在阻塞澄清或显式未决槽位。

#### Scenario: EVENT LLM 命中可直执行
- **WHEN** 事件由 EVENT 小 LLM 定为表内叶子且无其它阻塞
- **THEN** 系统 SHALL 允许直接执行
- **AND** MUST NOT 仅因 match_source=llm 而二次确认
---

### Requirement: 意图信封与事件数组分离

意图分析结果 SHALL 使用信封字段表达会话级语义（至少含 `target_type`、`content`、确认相关字段），MUST NOT 再使用顶层 `op` 或顶层 `action` 作为 CRUD/读/多事件开关。凡涉及字典事件的增删改结束或查询，MUST 通过非空 `events` 数组表达；闲聊与退出 MUST NOT 依赖 `events`（`events` 可空或不出现）。

#### Scenario: 闲聊无 events
- **WHEN** `target_type` 为 `conversation`
- **THEN** 响应 MAY 含自然语言 `content`
- **AND** MUST NOT 要求非空 `events` 才能返回成功

#### Scenario: 退出无 events
- **WHEN** `target_type` 为 `exit`
- **THEN** 系统 SHALL 结束会话语义
- **AND** MUST NOT 要求非空 `events`

#### Scenario: 响应无顶层 op/action
- **WHEN** 意图分析返回结构化结果
- **THEN** 权威契约 MUST NOT 要求调用方读取顶层 `op` 或顶层 `action`
- **AND** 涉事件语义 MUST 从 `events[]` 读取

### Requirement: 子项自带 op

`events[]` 每一项 MUST 包含 `op`，取值 MUST 为 `create`、`update`、`delete`、`end` 或 `read` 之一。计时结束 MUST 使用 `op=end`。开始计时或留下新记录 MUST 使用 `op=create`（并可带可选子项 `action` 为 `start` 或 `one`）。修改已有记录 MUST 使用 `op=update`；删除 MUST 使用 `op=delete`；查记录 MUST 使用 `op=read`。系统 MUST NOT 将「结束计时」表示为 `op=update`。

#### Scenario: 复合结束与开始
- **WHEN** 用户要结束睡眠并开始爬练习
- **THEN** `events` SHALL 至少含一项 `op=end` 对应睡眠
- **AND** SHALL 含另一项 `op=create` 对应爬练习（`action` 可为 `start`）
- **AND** MUST NOT 仅用单一顶层字段表达上述两件事

#### Scenario: 单事件也是长度为 1 的 events
- **WHEN** 用户仅开始爬练习
- **THEN** `events` SHALL 长度为 1
- **AND** 该项 `op` SHALL 为 `create`

### Requirement: 查记录子项自带时间窗

当子项 `op=read` 时，该项 SHALL 可携带自己的 `start_time` 与 `end_time`（Unix 秒）以界定拉取窗口，MAY 携带 `remark_keyword`。系统 MUST NOT 要求所有 read 子项共享唯一的顶层时间窗作为唯一权威来源。

#### Scenario: 两项读不同窗
- **WHEN** `events` 含两个 `op=read` 子项且各自 `start_time`/`end_time` 不同
- **THEN** 查记录执行 SHALL 按各子项窗口分别拉取（或等价按项过滤）
- **AND** MUST NOT 强制两子项使用同一顶层时间窗覆盖其自有窗口

### Requirement: 落库按子项 op 执行

确认后的喂养落库 SHALL 将 `events` 中 `op` 为 `create`、`update`、`delete`、`end` 的项组装为一次 Go batch；提交前 MUST 将全部 `end` 项排在非 `end` 项之前。系统 MUST NOT 用已删除的顶层 `op` 覆盖子项。仅当子项 `op` 为 `update` 或 `delete` 时，MAY 按事件现查最近历史 id；`create` 与 `end` MUST NOT 因「找不到可改/删记录」而失败。

#### Scenario: 结束睡眠并开始爬练习落库
- **WHEN** 已确认的 `events` 为睡眠 `end` 与爬练习 `create`
- **THEN** batch SHALL 先提交 end 再提交 create
- **AND** 爬练习 MUST 按新建计时处理
- **AND** MUST NOT 因爬练习无最近记录而跳过 create
---

### Requirement: Unique homophone span is rewritten before dimension rules

意图段解析 MUST 在各维本地规则、飞轮与小模型之前，用当前事件字典的正式名与 `extra_names` 做同音对照。仅当句中片段的带调拼音只对应一个事件词时，系统 MUST 将该片段替换为该事件词。对应零个或多个事件词时 MUST 保持该片段原文。

#### Scenario: Single event homophone is replaced

- **WHEN** 用户原文含与某一事件名同音、且字典中没有第二个事件词同音的片段
- **THEN** 后续维度解析 MUST 使用替换后的事件词
- **AND** 对外复述与十分钟对话 MUST 仍使用替换前的原文

#### Scenario: Ambiguous homophone stays

- **WHEN** 同一拼音对应两个或更多事件词
- **THEN** 系统 MUST NOT 替换该片段
---

### Requirement: Each intent request runs its own graph

同步与流式意图分析 MUST 用本次请求的文本进入意图图。同设备存在另一条尚未结束的意图请求时，本次请求 MUST NOT 因此挂起、等待对方终局，或把对方的回答当作本次回答返回。

#### Scenario: Second request while another is in flight

- **WHEN** 设备 D 已有一条意图分析尚未结束，同一设备再发来文本为 B 的意图分析
- **THEN** 系统 MUST 为 B 启动意图图
- **AND** MUST NOT 只返回第一条请求的终局

#### Scenario: Idle request still runs

- **WHEN** 设备 D 没有进行中的意图分析，请求文本为 A
- **THEN** 系统 MUST 以 A 启动意图图

### Requirement: Device barge buffer is not used

意图分析路径 MUST NOT 按设备读写插话缓冲，MUST NOT 因同设备已有进行中的一轮而把本句追加进缓冲，MUST NOT 在覆盖缺口时把本句与另一句拼接后重跑。

#### Scenario: Overlapping utterances are not concatenated

- **WHEN** 同一设备的两句在时间上重叠，其中一句的终局命中覆盖缺口
- **THEN** 系统 MUST NOT 因另一句还在缓冲里而拼句重跑
- **AND** 每一句 MUST 只解析自己的原话

#### Scenario: Stuck barge key does not block

- **WHEN** Redis 中仍有该设备的 `intent_barge` 键且状态为进行中
- **THEN** 新的意图分析 MUST 仍然进入意图图
---

### Requirement: 意图 LLM 人设覆盖宝宝照护记录域

feeding 意图相关维 LLM 的 system 人设（含 OP、事件、时间、数量、形态、备注、分句、查史播报策略、pending 澄清，以及预测两维与定位策略等内联人设）SHALL 以宝宝照护记录为领域表述，MUST NOT 将领域表述为仅限「母婴喂养」或仅喂养。人设 SHALL 可体现领域包含喂养、睡眠、换尿布、营养品、疫苗等可落库事件（具体事件以事件表为准）。

#### Scenario: OP 人设非仅喂养
- **WHEN** 系统组装 OP 轨（顶层轨）system 提示
- **THEN** 人设 SHALL 使用宝宝照护记录类表述
- **AND** MUST NOT 仅写「母婴喂养意图」作为唯一领域标签

### Requirement: other 边界不得以非喂养误伤照护记录

OP 轨语义纠偏中，将用户判为 `other` 的说明 MUST 基于「与宝宝照护记录无关」，MUST NOT 使用「非喂养」作为 other 的充分条件。换尿布、营养品、疫苗等照护落库口语 MUST NOT 仅因非喂养语义被纠偏为 other。

#### Scenario: 换尿布类口语不因非喂养进 other
- **WHEN** 用户段为「换尿布了」且无强制确认覆盖
- **THEN** OP 提示纠偏 SHALL NOT 要求仅因非喂养而判 other
- **AND** 合法落库意图 SHALL 可走 create（或其它非 other 轨，由整体定轨规则决定）
---

### Requirement: 意图链路关闭模型思考

喂养意图链路上的每一次 LLM 调用 MUST 使用 `llm_client.stream(thinking_enabled=False)`。provider 为 `aliyun_dashscope` 时，该请求 MUST 带 `enable_thinking: false`。诊所回答、诊所翻记录判定、成长轨迹、留意点的 LLM MUST 继续 `thinking_enabled=True` 并透出模型 reasoning。

#### Scenario: 意图分类不再生成思考

- **WHEN** 意图流式请求进入分类、切段、维度判定、备注、事件反查、播报策略、预测回答、澄清、漏答或日汇总的 LLM
- **THEN** 该次请求的 `thinking_enabled` MUST 为 false
- **THEN** 当前型号为通义千问时，请求 MUST 包含 `enable_thinking: false`

#### Scenario: 诊所回答仍开启思考

- **WHEN** 诊所流式回答调用 `stream_response`
- **THEN** 该次请求 MUST 仍为 `thinking_enabled=True`
- **THEN** 模型 reasoning MUST 仍按现有路径推到 thinking 事件

### Requirement: 意图等待期间轮换固定思考字幕

`thinking_enabled=False` 的 `stream_llm_collect` 从调用开始到该次调用结束，MUST 向外推送 thinking。第一条 MUST 在调用开始时立即发出，内容为 `\r努力思考中`。此后 MUST 每 1 秒在 `\r努力思考中` 与 `\r正在思考中` 之间切换。`\r` 后 MUST NOT 另加空格。模型 reasoning 文本 MUST NOT 出现在这些 thinking 事件里。调用结束（含失败返回）后 MUST 停止轮换。图节点经 `emit_thinking` 发出的固定编排字幕 MUST 保持原有文案。

#### Scenario: 调用一开始就显示第一句

- **WHEN** 意图链路的一次 LLM 调用刚开始、模型尚未返回正文
- **THEN** 客户端 MUST 收到 content 为 `\r努力思考中` 的 thinking 事件

#### Scenario: 超过一秒后换成另一句

- **WHEN** 同一次调用持续超过 1 秒
- **THEN** 下一条 thinking 的 content MUST 为 `\r正在思考中`
- **THEN** 再过 1 秒 MUST 回到 `\r努力思考中`

#### Scenario: 调用结束即停

- **WHEN** 该次 `stream_llm_collect` 返回或失败退出
- **THEN** MUST NOT 再推送新的轮换句

#### Scenario: 编排字幕文案不变

- **WHEN** 图节点在 LLM 之前推送「正在分析你的意图」一类固定字幕
- **THEN** 该条 content MUST 仍是原来的编排文案
---

### Requirement: 使用单例 llm_client

`classify_intent` SHALL 使用模块级 `llm_client` 实例，并通过 `LLMModelConfig`（或等价结构）传入 provider/name/max_in_flight，不得调用 `LLMClient(provider=..., model_name=...)` 这种不被支持的构造方式。

#### Scenario: 分类不再因构造参数失败
- **WHEN** 向量匹配降级到 LLM 分类且模型配置合法
- **THEN** 节点 SHALL NOT 抛出 `LLMClient.__init__() got an unexpected keyword argument 'provider'`
- **AND** SHALL 调用 `llm_client.invoke`（或项目既有统一 invoke 签名）完成分类
---
---

### Requirement: history 意图后处理

当意图分析结果为 history（历史查询）时，系统 SHALL 调用 LLM 判断数据需求，拉取对应历史记录，并生成自然语言回答。

#### Scenario: 查询今天的奶粉喂养量
- **WHEN** 用户输入"今天喝了多少奶粉"，意图分析结果为 target_type=history, action=search
- **THEN** 系统 SHALL 调用 LLM 判断需要 eventId 对应的事件类型和"today"时间范围
- **AND** 调用 go 侧 filter API 拉取今天的奶粉喂养记录
- **AND** 调用 LLM 将历史记录总结为自然语言回答
- **AND** 将回答内容填充到 IntentResponse 的 content 字段

#### Scenario: 查询最近一周的母乳喂次数
- **WHEN** 用户输入"最近喂了几次母乳"，意图分析结果为 target_type=history, action=search
- **THEN** 系统 SHALL 调用 LLM 判断需要 eventId 对应的母乳喂养事件和"last_7_days"时间范围
- **AND** 调用 go 侧 filter API 拉取最近一周的母乳喂养记录
- **AND** 调用 LLM 将历史记录总结为自然语言回答

#### Scenario: 查询上次喂奶时间
- **WHEN** 用户输入"上次喂奶是什么时候"，意图分析结果为 target_type=history, action=search
- **THEN** 系统 SHALL 调用 LLM 判断需要所有喂养事件的 eventIds 和"last_1"时间范围
- **AND** 调用 go 侧 filter API 拉取最近一条喂养记录
- **AND** 调用 LLM 将记录格式化为自然语言回答

### Requirement: suggest 意图后处理

当意图分析结果为 suggest（成长建议）时，系统 SHALL 调用 LLM 判断数据需求，拉取历史记录、检索向量库知识、获取宝宝画像，并生成个性化建议。

#### Scenario: 分析宝宝最近食量
- **WHEN** 用户输入"宝宝最近食量怎么样"，意图分析结果为 target_type=suggest, action=suggestion
- **THEN** 系统 SHALL 调用 LLM 判断需要所有喂养事件的 eventIds 和"last_7_days"时间范围
- **AND** 调用 go 侧 filter API 拉取最近一周的喂养记录
- **AND** 调用向量库检索"宝宝食量"相关知识
- **AND** 调用 go 侧获取宝宝画像（生日、性别）
- **AND** 调用 LLM 结合历史记录、知识和宝宝画像生成个性化建议
- **AND** 将建议内容填充到 IntentResponse 的 content 字段

#### Scenario: 分析宝宝睡眠情况
- **WHEN** 用户输入"宝宝最近睡得好吗"，意图分析结果为 target_type=suggest, action=suggestion
- **THEN** 系统 SHALL 调用 LLM 判断需要"睡觉"事件对应的 eventId 和"last_7_days"时间范围
- **AND** 调用 go 侧 filter API 拉取最近一周的睡眠记录
- **AND** 调用向量库检索"宝宝睡眠"相关知识
- **AND** 调用 go 侧获取宝宝画像
- **AND** 调用 LLM 生成个性化建议

### Requirement: feeding 意图保持不变

当意图分析结果为 feeding（喂养记录）时，系统 SHALL 直接返回，不进行后处理。

#### Scenario: 开始喂养记录
- **WHEN** 用户输入"开始喂奶"，意图分析结果为 target_type=feeding, action=start
- **THEN** 系统 SHALL 直接返回 IntentResponse，不调用 LLM 判断数据需求
- **AND** 不调用 go 侧 filter API

#### Scenario: 结束喂养记录
- **WHEN** 用户输入"结束喂奶"，意图分析结果为 target_type=feeding, action=end
- **THEN** 系统 SHALL 直接返回 IntentResponse，不进行后处理

### Requirement: conversation 意图保持不变

当意图分析结果为 conversation（对话）时，系统 SHALL 使用兜底文案，不进行后处理。

#### Scenario: 闲聊对话
- **WHEN** 用户输入"你好"，意图分析结果为 target_type=conversation, action=reply
- **THEN** 系统 SHALL 使用预设的兜底文案作为 content
- **AND** 不调用 LLM 判断数据需求
- **AND** 不调用 go 侧 filter API

### Requirement: LLM 数据需求判断失败时的 fallback

当 LLM 判断数据需求失败（如返回格式错误）时，系统 SHALL 使用默认配置。

#### Scenario: LLM 返回格式错误
- **WHEN** 调用 LLM 判断数据需求，返回的 JSON 格式无效
- **THEN** 系统 SHALL 使用默认配置：事件ID为空（拉取所有）、时间范围为最近 7 天

#### Scenario: LLM 返回未知的时间范围
- **WHEN** 调用 LLM 判断数据需求，返回的 time_range 不在可选值列表中
- **THEN** 系统 SHALL 使用默认时间范围：最近 7 天

#### Scenario: LLM 返回不存在的事件ID
- **WHEN** 调用 LLM 判断数据需求，返回的 event_ids 不在事件字典中
- **THEN** 系统 SHALL 忽略该事件ID，使用空列表（拉取所有类型）
---
---

### Requirement: Intent user message excludes event catalog

意图分类的用户消息 MUST 仅包含用户输入与分析指令，MUST NOT 再次嵌入可用事件名称列表或事件字典。事件目录 MUST 仅通过系统提示词注入（含 event id 与 name）。

#### Scenario: User message has no event list

- **WHEN** 意图分类节点构建 LLM 用户消息
- **THEN** 用户消息 SHALL 包含待分析的用户输入文本
- **AND** SHALL NOT 包含「可用事件类型」或等价事件名/事件目录 JSON 列表

#### Scenario: System prompt still carries event catalog

- **WHEN** 意图分类节点构建系统提示词且事件字典非空
- **THEN** 系统提示词 SHALL 包含可用事件的 id 与 name
---
---

### Requirement: 意图近况只保留三分钟

意图侧 MUST 按设备保留最近 3 分钟内家长听到的来回。超过 3 分钟的轮次 MUST NOT 进入漏答提示词。写入时 Redis 键过期 MUST 为 180 秒。该近况 MUST 与诊疗陪伴会话分开，MUST NOT 改变预测算法快照的过期时间。注入提示词时 MUST 称这段为近三分钟对话，且只作背景。

#### Scenario: 三分钟内的来回仍可注入

- **WHEN** 同一设备上一轮回答发生在 3 分钟以内，本轮走漏答自由回答
- **THEN** 提示词中的近况段 MUST 含有该轮家长原话与回答
- **THEN** 文案 MUST 标明这是近三分钟对话，并且只作背景

#### Scenario: 超过三分钟的来回丢掉

- **WHEN** 同一设备上一轮回答早于 3 分钟
- **THEN** 本轮漏答提示词 MUST NOT 含有该轮

#### Scenario: 写入后键只再活三分钟

- **WHEN** 意图返回前记下本轮听到的句子
- **THEN** `intent:recent_talk:{device_no}` 的过期时间 MUST 刷新为 180 秒

#### Scenario: 预测快照过期不变

- **WHEN** 预测算法快照写入 Redis
- **THEN** 该快照的过期时间 MUST 仍为 600 秒
---

### Requirement: 意图备注字段唯一为 remark

系统在意图分析信封、图状态、pending 澄清、分类提示词与意图缓存载荷中，SHALL 仅使用字段名 `remark`（含子项 `events[].remark`）表示备注专名或明细。系统 MUST NOT 定义、读写、序列化或在提示词 JSON 模板中使用字段名 `remark_keyword`。

#### Scenario: 分类输出使用 remark
- **WHEN** 用户说「吃菠菜了」且分类判定为 create「辅食」并带明细专名
- **THEN** 意图结果 SHALL 在对应 `events[]` 项上以 `remark` 承载该专名（如「菠菜」）
- **AND** MUST NOT 使用 `remark_keyword` 承载该专名

#### Scenario: 运行时与提示词无 remark_keyword
- **WHEN** 本变更实现完成
- **THEN** 分类 system 提示词与运行时意图路径（分类/确认/落库/查史/匹配）MUST NOT 再使用字段名 `remark_keyword`
- **AND** 旧 JSON 键名 MAY 仅出现在受 env 控制的 Chroma 一次性迁移实现中（用于读取并删除旧键）

### Requirement: 启动可选迁移 Chroma 旧备注键

系统 SHALL 提供环境变量（默认关闭），为 true 时在应用启动且意图缓存已初始化后，扫描 Chroma 集合 `feeding_intents` 各条目的 metadata payload：将顶层与 `events[]` 中的旧键 `remark_keyword` 在对应 `remark` 为空时写入 `remark`，并 MUST 删除旧键。本迁移 MUST NOT 修改 MySQL 或兄弟仓历史表。当「启动清空 feeding_intents」开关同时为 true 时，系统 MUST 跳过本迁移（清空优先）。迁移完成后日志 SHALL 提示运维将开关改回 false。

#### Scenario: 空 remark 时从旧键回填
- **WHEN** 某条 payload 顶层或子项仅有旧键值为「菠菜」且 `remark` 为空，且迁移开关为 true、清空开关为 false
- **THEN** 系统 SHALL 将该处 `remark` 设为「菠菜」并删除旧键

#### Scenario: 已有 remark 不覆盖
- **WHEN** 同条已有非空 `remark` 且仍带旧键
- **THEN** 系统 MUST NOT 用旧键覆盖 `remark`
- **AND** SHALL 删除旧键

#### Scenario: 清空优先
- **WHEN** 启动清空开关与迁移开关均为 true
- **THEN** 系统 SHALL 执行清空（或等价）且 MUST NOT 再对已清空集合做旧键迁移

#### Scenario: 默认不迁
- **WHEN** 迁移开关为 false 或未配置
- **THEN** 系统 MUST NOT 因启动而改写 feeding_intents 的备注字段

### Requirement: create 落库写入 history.remark

当子项 `op` 为 create（及同样走 batch 且携带备注的 update 等 CUD）且 `events[].remark`（或约定顶层 `remark`）去空白后非空时，系统在调用兄弟仓 batch 时 MUST 将该字符串写入请求项的 `remark` 字段，使落库后的喂养历史记录备注非空。

#### Scenario: 吃菠菜了确认后记录带备注
- **WHEN** 意图为 create「辅食」且 `events[].remark` 为「菠菜」，用户确认后 batch 至少一条成功
- **THEN** 提交给 history-service 的对应 item 的 `remark` SHALL 为「菠菜」

#### Scenario: 无备注时 remark 可空
- **WHEN** create 子项未带非空 `remark`
- **THEN** batch item 的 `remark` SHALL 为空串或等价省略，MUST NOT 臆造专名

### Requirement: read 与备注反查使用 remark

查记录拉史与分类后备注反查路径 SHALL 从意图子项或顶层的 `remark` 读取专名，并作为 filter 查询参数 `remark` 传递。系统 MUST NOT 再从 `remark_keyword` 读取筛选专名。

#### Scenario: 按备注筛选拉史
- **WHEN** read 子项带非空 `remark`（如「AD」）且执行查史
- **THEN** 系统调用 filter 时 SHALL 传递该 `remark` 值

#### Scenario: 反查命中写回 remark
- **WHEN** 备注反查唯一命中字典叶子
- **THEN** 系统 SHALL 将专名写回意图的 `remark`（子项与/或顶层），MUST NOT 写入 `remark_keyword`
---

### Requirement: 单事件零 LLM 多维拼装

当系统判定用户输入为单事件时，MUST 跳过分句 LLM 与满血结构化分类 LLM，MUST 将整句作为唯一段执行类型/事件/形态/量/时间多维解析并拼装意图结果。段内维级小 LLM 与明细备注小 LLM 可按需调用。拼装成功且无阻塞澄清时，意图结果的 `need_confirm` SHALL 为 false（或等价不触发 leaf_confirm），以便直接执行；MUST NOT 仅因拼装成功而默认 need_confirm=true。

#### Scenario: 短句记奶
- **WHEN** 用户输入「吃了120奶」且判定为单事件、槽位齐全
- **THEN** 系统 SHALL NOT 调用分句 LLM
- **AND** 拼装结果 SHALL 可直接落库而无需 leaf_confirm

#### Scenario: 单事件可走 EVENT 小 LLM 且直执行
- **WHEN** 用户输入「睡着了」类单事件经 EVENT 小 LLM 定事件且无阻塞
- **THEN** 系统 SHALL NOT 调用分句 LLM 或满血分类
- **AND** SHALL 允许直接执行而不因 llm 命中强制确认

### Requirement: 复合句仅 LLM 分句再段级多维

当判定为复合句（或单事件判定不确定）时，系统 SHALL 调用 LLM **仅分句**（MAY 附带句级 `target_type`），MUST NOT 要求该次 LLM 输出完整多 events 结构化落库 JSON。分句后 MUST 对每一段独立执行多维解析再拼装。

#### Scenario: 四事并列
- **WHEN** 用户输入「换尿布了，洗澡了，吃了120奶，睡觉了」
- **THEN** 系统 SHALL 得到不少于 2 段的分句结果并逐段多维
- **AND** SHALL NOT 因整句近邻某一历史「拉屎」说法而只落一条拉屎并丢弃其余段

### Requirement: 分句不得抹掉查史信号

分句输出 MUST 保留对各段成立的查史/次数/日词等类型信号（或通过句级 `target_type`/`history` 线索继承）。MUST NOT 将「今天 A 和 B 几次了」改写成不含「几次」的 create 口语而导致误记。

#### Scenario: 今天两件几次
- **WHEN** 用户输入「今天换尿布和喝奶几次了」
- **THEN** 各段多维结果的 `op` SHALL 为 `read`（或句级 history 下等价查史）
- **AND** SHALL NOT 将「换尿布」段解析为无次数信号的 create

### Requirement: 段内多维顺序与事件向量门槛

段内解析顺序 SHALL 为类型 → 事件 →（事件已定后）明细备注 → 量 → 时间。类型维 MUST：句级 `target_type`（若有）优先 → **类型关键字向量飞轮** → TYPE 小 LLM；MUST NOT 以「句内含睡/吃等弱喂养词」单独打成 create 并跳过飞轮与 TYPE LLM。开表/结束等形态 SHALL 由 TYPE 的 `op`（或等价）表达，MUST NOT 再插入独立必经的 SHAPE 小 LLM 维。事件维 MUST 按阶梯：正式名词典 → `extra_names` → 短说法向量（相似度门槛 **0.72**）→ Go 备注模糊反查 → 事件小 LLM；任一步唯一命中即可定事件。TIME / QTY SHALL 先规则，规则 miss（含时间半命中）后再小 LLM。

#### Scenario: 句级 history 压过段内口语
- **WHEN** 句级上下文为 history 且段文本为「今天换尿布了」类口语
- **THEN** 该段类型维 SHALL 保持查史（read），MUST NOT 仅因「了」记为 create

#### Scenario: 类型先飞轮再 LLM
- **WHEN** 无句级 type 且类型关键字库未命中「睡了多久了」
- **THEN** 系统 SHALL 调用 TYPE 小 LLM
- **AND** MUST NOT 因段含「睡」而直接 feeding+create

#### Scenario: EVENT 先别名再向量再反查再小 LLM
- **WHEN** 段文本为字典外实例词且某事件 `extra_names` 精确命中该词
- **THEN** 事件维 SHALL 在短说法向量、Go 反查与事件小 LLM 之前以该字典事件定稿

### Requirement: 失败引导重说禁止回退一次结构化

当分句失败，或任一段在类型维与事件维均无法得到可用结果时，系统 MUST 向用户返回引导重新表述的说明，MUST NOT 回退到一次结构化多 events 的旧分类主路径。

#### Scenario: 分句失败
- **WHEN** 分句 LLM 未产出可用段列表
- **THEN** 响应 SHALL 引导用户重说
- **AND** SHALL NOT 调用已删除的满血多 events 分类主路径

### Requirement: 删除一次结构化主路径

系统 MUST NOT 再将「整表事件字典 + 一次输出完整 events[]（含 op/quantity/unix 等）」作为意图冷/热路径的默认分类契约。遗留提示词与节点若仍存在 MUST 不再被意图主图调用。

#### Scenario: 主图不进满血 classify
- **WHEN** 构建并执行改造后的意图主路径
- **THEN** 系统 SHALL NOT 以满血 `INTENT_CLASSIFICATION` 多 events JSON 作为默认产出步骤
---

### Requirement: extra_names 作类别实例别名

事件字典字段 `extra_names` SHALL 表示该事件的近义或**实例词**（属于该事件类别的具体物名）。段 EVENT 维在正式名词典匹配未命中时，MUST 对段文本（及可选轻归一后的核心词）与全表各事件 `extra_names[]` 做**精确**比较。唯一命中时 MUST 将 `event_id`/`event_name` 定为该字典事件，并将命中别名词写入该段意图项的 `remark`。系统 MUST NOT 为此新建独立别名表或 Hub 别名 CRUD；维护沿用既有字典 `extraNames` 编辑能力。

#### Scenario: 菠菜定为辅食并备注
- **WHEN** 辅食事件的 `extra_names` 含「菠菜」，用户段文本为「菠菜」或等价仅含该实例词的记事句，且正式名词典未先命中
- **THEN** 该段 SHALL 解析为字典事件「辅食」（或该事件正式名）及对应 `event_id`
- **AND** 该段意图项的 `remark` SHALL 为「菠菜」
- **AND** MUST NOT 因「菠菜」≠「辅食」字面而调用满血多 events 分类或建新事件类型

#### Scenario: 一词多事件须消歧
- **WHEN** 同一别名词出现在两个及以上不同事件的 `extra_names` 中且段文本精确命中该词
- **THEN** 系统 SHALL 发起消歧（pending）列出这些字典事件
- **AND** SHALL NOT 静默任选其一落库

### Requirement: EVENT miss 后段级 Go 备注反查

当段 EVENT 维经词典名、`extra_names`、短说法向量均未得到可用 `event_id` 时，系统 SHALL 以该段原文或剥离钟点/量词后的核心词作为 `remark` 关键字，调用与既有备注反查相同的 Go filter（本设备、近窗、小 limit、空 `eventIds`）做模糊反查。唯一叶命中时 MUST 写入该叶子 `event_id`/`event_name`，并将用于反查的关键字写入 `remark`。多叶命中 MUST 消歧。零命中时 MUST NOT 新建事件类型，MUST NOT 用常识升格为某字典类别而跳过反查；SHALL 进入 `intent-dim-llm-fallback` 的 EVENT 小 LLM，仅当小 LLM 仍空时才引导重说或无法识别。

#### Scenario: AD 反查营养品
- **WHEN** 段文本核心词为「AD」，词典名与 `extra_names` 与短说法向量均未定事件，近窗备注含 AD 的记录均落在营养品
- **THEN** 段级备注反查后该段 SHALL 使用字典「营养品」与对应 `event_id`，且 `remark` 为 AD（或所用关键字）
- **AND** SHALL NOT 在反查前把全量 history 注入分句或满血分类 prompt

#### Scenario: 反查零命中再走事件小 LLM
- **WHEN** 段 EVENT 阶梯走至 Go 反查且近窗无命中
- **THEN** 系统 SHALL 调用 EVENT 小 LLM 尝试表内对齐
- **AND** 仅当小 LLM 仍未给出 `event_id` 时 SHALL 反馈无法识别或引导重说
- **AND** MUST NOT 设置新建事件类型并落库该专名

### Requirement: 全事件允许 LLM 明细备注

任意已定事件的段，在 EVENT 维完成后，系统 SHALL 调用专用小 LLM（提示词常量落在 `prompts/system.py`）从段原文抽取自由明细备注；输出可为空字符串。MUST NOT 用规则硬截「有点黄」类描述作为唯一备注来源。若 `extra_names` 或 Go 反查已写入非空 `remark`，且 LLM 返回非空且与已有不同，SHALL 合并（默认：已有在前，中文逗号拼接，去包含重复）；若 LLM 返回空则保留已有 `remark`。拼装后的 `remark` MUST 进入确认话术与 batch 落库字段。

#### Scenario: 尿尿有点黄
- **WHEN** 段文本为「尿尿了，这次有点黄」且事件已定为尿尿（或等价字典名）
- **THEN** 明细 LLM 抽取后该段 `remark` SHALL 含「有点黄」类明细（可带归一后的短句）
- **AND** 确认与落库 payload SHALL 带出该 `remark`

#### Scenario: 别名备注不被空 LLM 冲掉
- **WHEN** 段经 `extra_names` 命中已写入 `remark=菠菜`，且明细 LLM 返回空
- **THEN** 该段最终 `remark` SHALL 仍为「菠菜」
---

### Requirement: 用 conversation_id 与 pending 判断首轮

意图路径 SHALL 用请求中的 `conversation_id` 加上内存澄清仓（`clarification_store`）是否存在 pending 来判断是否连续对话。系统 MUST NOT 把 clinic 陪伴会话当作意图 CRUD 的上下文。系统本变更 MUST NOT 依赖每轮对话全文账本才能工作。

#### Scenario: 无 conversation_id 视为首轮
- **WHEN** 请求未带 `conversation_id`（或空）且澄清仓无对应 pending
- **THEN** 系统 SHALL 按新对话处理（可走意图缓存或分类）
- **AND** SHALL NOT 读取 clinic companion_session 作为本轮意图上下文

#### Scenario: 有 cid 无 pending 视为新一轮意图
- **WHEN** 请求带已有 `conversation_id` 但澄清仓无该 id 的 pending
- **THEN** 系统 SHALL 按独立意图处理（可命中意图缓存）
- **AND** SHALL NOT 把上一轮已结束的确认状态当作仍有效

#### Scenario: 有 cid 且有 pending 视为连续确认
- **WHEN** 请求带 `conversation_id` 且澄清仓存在 pending
- **THEN** 系统 SHALL 先硬匹配「是的 / 1 / 取消」类回复
- **AND** 硬匹配未中且为自由文本时 MAY 调用澄清 LLM
- **AND** 硬匹配命中时 MUST NOT 调用澄清 LLM
---

### Requirement: 计时结束口语规则须先于默认开表

当段经 TYPE 飞轮或 TYPE LLM 判定为结束计时（`op=end` 或等价），或类型关键字/提示明确表达「醒了/睡醒/起床」等结束语义时，系统 SHALL 将意图定为结束，MUST NOT 仅因段内含「睡」等喂养词默认 `create`+`start`。独立 SHAPE 小 LLM MUST NOT 再作为必经步骤。

#### Scenario: 睡醒了定为 end
- **WHEN** 用户输入「睡醒了」且 TYPE 路径定为结束睡眠
- **THEN** 拼装结果的 `op` SHALL 为 `end`（或等价结束语义）
- **AND** MUST NOT 询问「现在开始睡眠」
---

### Requirement: 缓存命中后覆盖钟点与数量

当意图缓存高置信命中且进入免确认执行路径前，系统 SHALL 从本轮用户原文用轻量规则抽取钟点（clock）与数量（quantity），并覆盖到缓存 `events[]` 对应字段后再执行。覆盖 MUST NOT 修改 `op`、`event_id`、`action` 等骨架字段。数量抽取 MUST 优先匹配带毫升/ml/「吃了」等上下文的数字，MUST NOT 把「X点」「X:MM」中的小时或分钟误当作数量。钟点抽取 MUST 识别「N点」「N点M分」以及半角/全角冒号形式「H:MM」。

#### Scenario: 单条种子覆盖五点与毫升
- **WHEN** 缓存文档为「记录吃了120毫升配方奶」且 payload 为单条配方奶 create
- **AND** 用户说「记录5点吃了120毫升配方奶」且缓存命中
- **THEN** 系统 SHALL 将 `events[0].start_time` 设为当日（Asia/Shanghai）5 点对应 Unix 秒（或语义等价）
- **AND** quantity 保持或覆盖为 120
- **AND** 落库 startTime MUST NOT 默认为「现在」而忽略已抽取的 5 点

#### Scenario: 冒号钟点换尿布不写数量
- **WHEN** 用户说「5:46的时候换尿布了」且缓存或分类得到换尿布 create
- **AND** 槽位覆盖或数量回填运行
- **THEN** 系统 SHALL 将 start_time 解析为当日 5:46（Asia/Shanghai）
- **AND** MUST NOT 将 quantity 设为 5 或 46
- **AND** 回执 MUST NOT 出现「已记录换尿布 5」这类把钟点误当数量的文案

#### Scenario: 无钟点则不强制改时间
- **WHEN** 缓存命中且原文无钟点词
- **THEN** 系统 MAY 保持 payload 中空的 start_time，执行层按现有规则用当前时间
- **AND** MUST NOT 因本条凭空写入错误历史钟点

### Requirement: 多钟点对单条事件强制降级 LLM

当规则从原文抽到不少于两个钟点，且缓存（或当前 intent）`events` 长度等于 1 时，系统 SHALL 取消本次缓存免确认命中，改为走分类 LLM 路径（可再确认）。系统 MUST NOT 在该情况下用单条事件硬盖多个钟点，也 MUST NOT 在覆盖节点内擅自拆成多条 events。

#### Scenario: 三钟点一句对单条种子
- **WHEN** 用户说含今天 5 点、7 点、8 点三次喂养的句子
- **AND** 向量命中仅含一条 create 的种子
- **THEN** 系统 SHALL 不按该缓存免确认执行
- **AND** SHALL 进入 classify_intent（或等价分类）路径

### Requirement: 起止双钟点不触发多钟点降级

当原文可解析为单段计时的起止（恰好两个钟点，或含「到/至/～」等起止连接），且当前 `events` 长度为 1 时，槽位覆盖 SHALL 将两钟点写入该子项的 `start_time`/`end_time`，MUST NOT 因此取消缓存命中并强制分类。当钟点不少于 3 个且 events 长度为 1 时，系统仍 SHALL 强制降级分类（多段喂养）。

#### Scenario: 八点到八点半不降级
- **WHEN** 缓存命中单条计时 create
- **AND** 用户说「8点到8点半母乳」
- **THEN** 系统 SHALL 保持可免确认执行路径（若原已命中）
- **AND** 该子项 start_time/end_time SHALL 对应该两钟点

#### Scenario: 三钟点仍降级
- **WHEN** 原文含三个及以上钟点且 events 长度为 1
- **THEN** 系统 SHALL 取消缓存免确认并进入分类路径

### Requirement: 时长与钟点组合覆盖闭合区间

槽位覆盖（及分类后同等规则回填若适用）SHALL 能抽取「N分钟/N分」时长，并与 0/1 个钟点组合成闭合 `start_time`/`end_time`：有钟点则 start=钟点、end=start+时长；无钟点则 start=now−时长、end=now。

#### Scenario: 覆盖母乳十分钟无钟点
- **WHEN** 缓存命中母乳计时 create 且用户说「母乳10分钟」
- **THEN** 覆盖后 end_time − start_time SHALL 约为 600 秒
- **AND** end_time SHALL 接近当前时刻

### Requirement: 昨晚昨夜复合日段解析为昨日晚上钟点

钟点抽取 MUST 识别紧邻钟点前的复合日段「昨晚」「昨夜」，语义为相对「今天」日偏移 −1，并按晚上口语将 1–11 点映射为 13–23（12 点保持为 12 或按现有晚上段规则）。解析结果 MUST 可供槽位覆盖与落库前覆盖写入 `start_time`/`end_time`（Unix，Asia/Shanghai）。

#### Scenario: 昨晚六点洗澡
- **WHEN** 用户原文为「昨晚6点洗澡了」（或语义等价「昨晚六点」）
- **AND** 槽位覆盖或落库前时间覆盖运行
- **THEN** 系统 SHALL 将对应 create 子项的时间解析为**昨天** 18:00（Asia/Shanghai）的 Unix 秒（或语义等价）
- **AND** MUST NOT 落成**今天** 06:00

#### Scenario: 昨夜冒号钟点
- **WHEN** 用户原文含「昨夜18:30」或「昨夜6:30」且进入时间覆盖
- **THEN** 系统 SHALL 将钟点落在昨日对应时刻（6:30 须按晚上段理解为 18:30，若原文已是 18:30 则保持 18:30）

### Requirement: 半命中钟点强制降级 LLM 且禁止残缺覆盖

当规则从原文抽到不少于一个钟点，但去掉已匹配钟点 span 后的残留文本仍含未消费的日或时段时间词（包括但不限于：昨天/昨日/前天/今天/今日、昨晚/昨夜、早上/早晨/上午/中午/下午/傍晚/晚上/夜里/晚间、今早/今晚等）时，系统 SHALL 视为半命中：

1. 若处于缓存命中后的 `overlay_slots`（或等价节点），SHALL 取消本次缓存免确认命中并进入 classify（或等价分类）路径，行为与多钟点强制降级一致（清除免确认执行前提）。
2. 落库前或覆盖路径调用的 `apply_time_slots_to_events`（或等价）MUST NOT 用该半命中下的残缺 clock 写入/覆盖 `start_time`/`end_time`。

当未抽到任何钟点时，即使原文含日段词，本 Requirement MUST NOT 仅因此强制取消缓存命中。当已抽到钟点且残留无上述时间词时，系统 SHALL 允许按既有规则覆盖钟点。

#### Scenario: 未知日段加钟点半命中降级
- **WHEN** 缓存命中单条 create
- **AND** 用户原文抽到至少一个钟点，但匹配 span 挖空后仍残留未识别日/段时间词（例如尚未纳入合法前缀的说法 +「6点」）
- **THEN** 系统 SHALL 不按该缓存免确认执行
- **AND** SHALL 进入 classify_intent（或等价分类）路径
- **AND** MUST NOT 仅用残缺「6点」写成今日 06:00 并落库

#### Scenario: 完整昨晚六点不因残留误降级
- **WHEN** 用户说「昨晚6点洗澡了」且「昨晚」已被合法解析进同一 clock 匹配
- **AND** 挖空匹配 span 后无未消费日/段时间词
- **THEN** 系统 MUST NOT 仅因本半命中规则取消覆盖
- **AND** 时间 SHALL 为昨日 18:00（见上一 Requirement）

#### Scenario: 无钟点仅有昨晚不强制降级
- **WHEN** 缓存命中且用户说「昨晚洗澡了」且规则未抽到任何钟点
- **THEN** 本半命中规则 MUST NOT 单独取消缓存命中
- **AND** 系统 MAY 按既有无钟点规则处理时间（如默认现在）

#### Scenario: 分类后半命中不踩 LLM 时间
- **WHEN** 分类路径已为子项写入正确 `start_time`/`end_time`
- **AND** 落库前覆盖检测到原文对规则抽取为半命中
- **THEN** 系统 MUST NOT 用残缺规则 clock 覆盖已有时间字段
---

### Requirement: 用户输入字段对齐

向量匹配与意图分类节点 SHALL 从 Pydantic 意图 State 读取 `user_input` 作为用户自然语言文本，不得仅依赖不存在的 `text` 字段导致空输入。

#### Scenario: 路由注入的文本可被向量节点使用
- **WHEN** 路由将 `user_input` 写入初始 State 且未写入 `text`
- **THEN** 若仍存在事件名向量匹配节点，SHALL 使用该 `user_input` 执行检索；若不存在该节点，本场景不适用但分类节点场景仍生效

#### Scenario: 路由注入的文本可被分类节点使用
- **WHEN** 路由将 `user_input` 写入初始 State 且未写入 `text`
- **THEN** `classify_intent` SHALL 使用该 `user_input` 构建 LLM 消息

### Requirement: 模型配置字段对齐

意图分类（及依赖模型配置的意图节点）SHALL 从 Pydantic 意图 State 读取 `model_config`，不得仅依赖不存在的 `model` 字段导致错误默认模型 silently 生效而不读路由配置。

#### Scenario: 路由模型配置生效
- **WHEN** 路由写入 `model_config.provider` 与 `model_config.name`
- **THEN** `classify_intent` 创建 LLM 客户端时 SHALL 使用上述配置

### Requirement: 意图结果主路径为 IntentResult

意图图在分类、备注反查与确认相关管线中 SHALL 将意图结果存为 Pydantic `IntentResult`（名称以实现为准），MUST NOT 以无模式字典作为主路径唯一载体。

#### Scenario: 分类后 State 含 IntentResult
- **WHEN** `classify_intent` 成功
- **THEN** State 上的意图结果 SHALL 暴露 `op`、`event_name`、`event_id` 等字段供后续节点属性或等价访问
- **AND** 备注反查节点 SHALL 能更新该结果上的 `event_id` / `remark_keyword` 而不退回无模式 dict 主存储

### Requirement: IntentResult 归一容忍字符串默认字段为 null

`coerce_intent_result`（或等价图内意图结果归一入口）在接收字典入参时，对模型中类型为非 Optional 字符串、默认值为空串的字段（至少包含 `confirm_message`），若入参值为 `None`，MUST 在校验前归一为 `""`（或产生等价合法 `IntentResult`），MUST NOT 因该 null 触发 `ValidationError`。

#### Scenario: confirm_message 为 None 的字典可归一
- **WHEN** 调用方传入含 `"confirm_message": None` 的意图结果字典给 `coerce_intent_result`
- **THEN** 返回的 `IntentResult` SHALL 校验成功
- **AND** `confirm_message` SHALL 为空字符串（或与默认空串语义等价）

#### Scenario: 已有字符串值保持不变
- **WHEN** 入参字典的 `confirm_message` 为非空字符串
- **THEN** 归一后的 `IntentResult.confirm_message` SHALL 等于该字符串
---

### Requirement: 系统支持 intent 流式响应

系统 SHALL 支持通过 `/v1/analyze/intent/stream` 端点以 SSE 方式流式返回意图分析结果。非流式 `/v1/analyze/intent` SHALL 返回同一套意图图的 JSON 结果（无 thinking 事件）。两入口 MUST NOT 一个走 clinic、一个走意图图。

#### Scenario: 非流式请求（默认）
- **WHEN** 客户端调用 `/v1/analyze/intent`
- **THEN** 系统返回 JSON 格式的意图分析结果
- **AND** 不暴露节点执行进度
- **AND** 业务语义与 stream 最终 answer 一致

#### Scenario: 流式请求
- **WHEN** 客户端调用 `/v1/analyze/intent/stream`
- **THEN** 系统通过 SSE 返回 thinking 事件
- **AND** 每个相关节点执行时发送 thinking 事件
- **AND** 最终发送 answer 事件包含意图结果

### Requirement: 流式响应暴露节点思考进度

系统 SHALL 在流式响应中通过 thinking 事件暴露意图图节点的执行进度。

#### Scenario: 意图缓存节点进度
- **WHEN** 执行意图缓存匹配节点
- **THEN** 发送 thinking 事件，`node` 为实际节点名，`status` 为 running
- **AND** SHALL NOT 再发送 `match_event_by_vector` 节点进度

#### Scenario: LLM 分类节点进度
- **WHEN** 执行 classify_intent 节点
- **THEN** 发送 thinking 事件：节点为 `classify_intent`，`status` 为 `running`

#### Scenario: 历史执行节点进度
- **WHEN** 执行 Python 历史 CRUD 或查记录生成节点
- **THEN** 发送对应节点的 thinking 事件
- **AND** SHALL NOT 再发送 `call_clinic_agent` 节点进度

### Requirement: 流式响应最终返回意图结果

系统 SHALL 在所有节点执行完成后，通过 answer 事件返回最终意图结果，其字段语义 SHALL 与非流式 `IntentResponse` 一致（含 `content`、`op`、`events`、`need_confirm`）。

#### Scenario: 返回意图结果
- **WHEN** 所有节点执行完成
- **THEN** 发送 answer 事件，包含完整的意图分析结果
- **AND** 关闭 SSE 连接

### Requirement: Intent stream classify emits LLM reasoning

当 `/v1/analyze/intent/stream` 冷启动图路径执行 `classify_intent` 时，系统 SHALL 以 `llm_client.stream(thinking_enabled=True)` 调用分类 LLM，并将 reasoning 增量经 custom 流（或等价）以 SSE `type=thinking` 透出。分类回答正文（JSON）SHALL 聚合后再解析写入 `intent_result`；SHALL NOT 将半截 JSON 作为 `type=answer` 推送。

#### Scenario: Classify reasoning before answer

- **WHEN** 流式冷启动进入 `classify_intent` 且模型返回非空 reasoning
- **THEN** 客户端 SHALL 先收到一条或多条含 reasoning 的 `thinking` 事件，再在图完成后收到 `answer`

#### Scenario: Classify JSON not streamed as answer tokens

- **WHEN** 分类 LLM 流式产出 answer content 片段
- **THEN** 系统 SHALL 聚合 content 用于解析意图，SHALL NOT 将这些片段作为 intent SSE 的 `type=answer` 增量

### Requirement: Intent stream pending path emits LLM reasoning

当 `/v1/analyze/intent/stream` 携带有效 `conversation_id` 且进入 pending 澄清并调用澄清 LLM 时，系统 SHALL 在返回最终 `answer` 之前，将该次 LLM 的 reasoning 增量以 SSE `type=thinking` 透出。SHALL NOT 在流式 pending 路径上先 `invoke` 完成澄清再仅推送一条 `answer`（无 thinking 通道）。非流式 `/v1/analyze/intent` 的 pending 处理 MAY 继续同步 `invoke`。

#### Scenario: Pending stream shows reasoning then answer

- **WHEN** 客户端对 `/v1/analyze/intent/stream` 发送 pending 续聊且澄清 LLM 产生非空 reasoning
- **THEN** 客户端 SHALL 收到 `thinking` 增量后再收到 `answer` 与 `[DONE]`（或等价结束标记）

#### Scenario: Non-stream pending unchanged shape

- **WHEN** 客户端对非流式 `/v1/analyze/intent` 发送 pending 续聊
- **THEN** 系统 SHALL 返回完整 JSON 意图响应，且不要求 SSE thinking 事件
---

### Requirement: classify 后按 target_type 路由

`classify_intent` 完成后，意图图 SHALL 根据操作与 `intent_result.target_type` 进入对应后处理，不得一律 END，也不得将 history/conversation 送入 clinic agent。

#### Scenario: feeding 进入确认或执行
- **WHEN** 分类结果为喂养 CRUD（含多事件）
- **THEN** 下一节点 SHALL 为确认 pending 或 Python 历史执行（以实现分支为准）
- **AND** SHALL NOT 为 `call_clinic_agent`

#### Scenario: history 进入意图图内拉史
- **WHEN** 分类结果 `target_type` 为 `history` 或 `op=read`
- **THEN** 图 SHALL 执行拉史与生成回答后结束
- **AND** SHALL NOT 将下一节点设为 `call_clinic_agent`

#### Scenario: conversation 直接结束
- **WHEN** 分类结果 `target_type` 为 `conversation`
- **THEN** 图 SHALL 结束并带 `content`
- **AND** SHALL NOT 进入 clinic agent

#### Scenario: exit 直接结束
- **WHEN** 分类结果 `target_type` 为 `exit`
- **THEN** 图 SHALL 结束且不进入确认或 clinic

### Requirement: feeding 与 history 依赖 events，conversation/exit 不依赖

当 `target_type` 为 `feeding` 时，系统 SHALL 要求非空 `events` 且子项 `op` 属于喂养写路径（`create|update|delete|end`）方可进入落库准备。当 `target_type` 为 `history` 时，系统 SHALL 要求非空 `events` 且含 `op=read`（或等价投影）方可进入查记录。当 `target_type` 为 `conversation` 或 `exit` 时，系统 MUST NOT 因 `events` 为空而失败。

#### Scenario: feeding 无 events 不得落库
- **WHEN** `target_type=feeding` 且 `events` 为空
- **THEN** 系统 MUST NOT 调用历史 batch 落库

#### Scenario: history 经 events 读
- **WHEN** `target_type=history` 且 `events` 含带窗口的 `op=read` 项
- **THEN** 系统 SHALL 按子项执行查记录路径

#### Scenario: exit 直接结束
- **WHEN** `target_type=exit`
- **THEN** 图 SHALL 可结束会话语义
- **AND** MUST NOT 要求 `events` 非空
---

### Requirement: 仅日词无钟点须本地填窗且跳过 TIME LLM

当段文本含日历日词（至少支持今天/昨天/前天/本周或实现已支持的等价词）、且无可解析钟点/相对钟点线索，并需要时间窗时，系统 SHALL 在段 TIME 维使用本地日词规则（如 `parse_day_word_window` / `enum_to_unix` 语义，Asia/Shanghai）填入起止 unix。该路径 MUST NOT 调用 TIME 小 LLM，MUST NOT 因此写入 dimension=time 的规则缺口记录。

#### Scenario: 昨天几次不走 TIME LLM
- **WHEN** 用户说「昨天拉了几次屎」（或语义等价的 daily 查史）且段需时间窗
- **THEN** 系统 SHALL 以本地规则得到「昨天」日历日对应 unix 窗
- **AND** MUST NOT 为该段调用 TIME 小 LLM
- **AND** MUST NOT 仅因本句写入 time 规则缺口

#### Scenario: 日词加钟点不吃整日捷径
- **WHEN** 段同时含日词与可解析钟点（如「昨天晚上八点」）
- **THEN** 系统 MUST NOT 仅用整日窗短路而忽略钟点
- **AND** SHALL 走钟点/相对时间解析路径（规则、飞轮或必要时 LLM）
---

### Requirement: 计时闭合补记按时长与钟点填写起止

当用户对计时类叶子（字典 `event_type=time`）表达已发生的一段时长或起止时刻时，系统 SHALL 生成 create 且 `start_time` 与 `end_time` 均大于 0（闭合区间），MUST NOT 将该类补记落成 `end_time=0` 的进行中开表。时长字段 MUST NOT 误写入 `quantity`/`eventNumber`（除非用户同时给出可计量的毫升等数量语义）。

#### Scenario: 有钟点加时长
- **WHEN** 用户说「早上8点母乳10分钟」且事件为计时叶子母乳
- **THEN** 落库 startTime SHALL 为当日（Asia/Shanghai）08:00
- **AND** endTime SHALL 为 08:10
- **AND** endTime MUST NOT 为 0

#### Scenario: 无钟点仅时长
- **WHEN** 用户说「母乳10分钟」且无钟点词
- **THEN** endTime SHALL 约为当前时刻
- **AND** startTime SHALL 约为当前时刻减去 10 分钟
- **AND** endTime MUST NOT 为 0

#### Scenario: 双钟点起止
- **WHEN** 用户说「8点到8点半母乳」（或等价两钟点起止）且单条计时 create
- **THEN** startTime SHALL 对应较早钟点、endTime 对应较晚钟点
- **AND** 系统 MUST NOT 仅因两个钟点而对单条 events 取消缓存命中并强制走分类

### Requirement: 有进行中时仍可插入闭合补记

当同设备同 eventId 已存在进行中记录（end_time=0）时，系统仍 SHALL 能通过 batch create 插入另一条 `endTime>0` 的闭合记录。系统 MUST NOT 为通过该场景而要求修改 Go 侧互斥逻辑（Go 仅拦截再次 endTime=0）。

#### Scenario: 进行中母乳时补记十分钟
- **WHEN** 设备上母乳已有进行中记录
- **AND** 用户确认「母乳10分钟」类闭合补记且 Python 提交 endTime>0
- **THEN** batch 对该 create SHALL 成功（或等价 ok）
- **AND** MUST NOT 因「已在进行中」失败

### Requirement: 无时长的单点开始仍开表

当计时 create 仅有开始钟点或「开始」语义、且无时长、无第二结束钟点时，系统 SHALL 继续以 `end_time=0` 开表。

#### Scenario: 开始母乳无时长
- **WHEN** 用户说「开始母乳」或「早上8点开始母乳」且无分钟时长、无结束钟点
- **THEN** 落库 endTime SHALL 为 0
---

### Requirement: one 类增删的 eventNumber 为 1

当字典叶子的 `type` 或 `event_type` 为 `one`，且子操作为新增或删除时，系统 MUST 将该落库项的 `eventNumber` 设为 1。系统 MUST NOT 因句子里没有数量而写成 0，也 MUST NOT 采用句子里解析出的其它数量。

#### Scenario: 新增 one 类

- **WHEN** 用户记一笔字典类型为 `one` 的事件，且句子里没有数量
- **THEN** 落库项的 `eventNumber` 为 1

#### Scenario: 删除 one 类

- **WHEN** 用户删除字典类型为 `one` 的事件
- **THEN** 落库项的 `eventNumber` 为 1

### Requirement: number 与 time 以及修改保持原数量

`number` 类事件的 `eventNumber` MUST 仍为解析出的数量。`time` 类事件 MUST 保持现有赋值，包括动作名为 `one` 的计时补记。修改 MUST 继续使用选中历史行上的 `eventNumber`，MUST NOT 强制写成 1。

#### Scenario: 配方奶仍用毫升

- **WHEN** 用户记录 `number` 类事件且数量为 120
- **THEN** 落库项的 `eventNumber` 为 120

#### Scenario: 修改不强制为 1

- **WHEN** 用户修改一条已有记录
- **THEN** 落库项的 `eventNumber` 来自该历史行，而不是固定 1
---

### Requirement: 一次性事件回执不念数量

叶子类型为 `one` 时，入库成功回执 MUST NOT 包含 `eventNumber`。新增 MUST 形如「已记录{事件名}。」，修改 MUST 形如「已修改{事件名}。」。计量事件的回执 MUST 仍带数量和单位。发给 Go 的 `eventNumber` MUST 保持现状，`one` 的新增和删除仍为 1。

#### Scenario: 尿尿新增不说 1

- **WHEN** 用户说「尿尿了」，叶子类型为 `one`，入库成功且 `eventNumber` 为 1
- **THEN** 回执 MUST 为「已记录尿尿。」
- **THEN** 回执 MUST NOT 包含「1」

#### Scenario: 配方奶仍报用量

- **WHEN** 计量事件新增成功，数量为 120，单位为 ml
- **THEN** 回执 MUST 包含「120」和单位

#### Scenario: 修改一次性事件不说数量

- **WHEN** 修改一个类型为 `one` 的事件且入库成功
- **THEN** 回执 MUST 为「已修改{事件名}。」
- **THEN** 回执 MUST NOT 拼接 `eventNumber`
---

### Requirement: Parent events must not be recorded

系统 MUST NOT 将带有子事件的父事件作为最终喂养落库 `event_id`。仅无子节点的叶子事件允许进入 feeding 落库与数据飞轮写入。落库结果 MUST 精确到子事件。

#### Scenario: Leaf event can be finalized

- **WHEN** 匹配结果的 `event_id` 在当前事件字典中不作为任何事件的 `parent_id`
- **THEN** 系统 MAY 将该事件作为喂养意图最终结果返回或落库

#### Scenario: Parent event cannot be finalized

- **WHEN** 匹配结果的 `event_id` 出现在任一事件的非空 `parent_id` 集合中
- **THEN** 系统 MUST NOT 直接作为 feeding 最终结果落库
- **AND** MUST 进入父事件消歧流程

### Requirement: Parent hit forces disambiguation

名称、向量或 LLM 任一路径在 **create/update/delete（喂养落库）** 命中父事件时，系统 MUST 强制消歧：返回该父类下的子事件选项与澄清问句，并写入 pending 会话状态。MUST NOT 以父事件高置信直接结束 feeding 落库。本条 MUST NOT 适用于 `op=read` / `target_type=history`：查记录命中父事件走是/否确认后展开叶子拉史，不得改成选叶子。

#### Scenario: Parent name triggers child options
- **WHEN** 用户输入精确匹配某父事件的 `event_name`（或约定的等价名称字段）
- **AND** 该句不是查记录句式
- **AND** 该父事件存在一个或多个子事件
- **THEN** 响应 SHALL 进入消歧状态
- **AND** SHALL 包含子事件选项列表与澄清问句
- **AND** SHALL 提供可用于续聊的 `conversation_id`

#### Scenario: Vector or LLM parent hit is rewritten to disambiguation
- **WHEN** 分类得到的 `event_id` 为父事件
- **AND** `op` 为 create、update 或 delete
- **THEN** 系统 MUST NOT 以该父事件高置信直接结束 feeding
- **AND** MUST 改写为针对其子事件的消歧响应

#### Scenario: History parent hit is not child picker
- **WHEN** 分类 `op=read` 且 `event_id` 为父事件
- **THEN** 系统 MUST NOT 进入 `parent_disambiguation` 选叶子
- **AND** SHALL 按查记录确认或缓存命中路径处理该父 id

### Requirement: Free-text continuation on same intent endpoint

主交互 MUST 使用同一意图输入接口与同一输入框。请求 MAY 携带 `conversation_id`。用户对澄清问句的回应 MUST 视为自由文本（任意内容都可能出现），MUST NOT 要求 `confirm|reject` 枚举才能继续。

#### Scenario: Continue disambiguation with typed reply

- **WHEN** 上一轮已返回消歧 pending 与 `conversation_id`
- **AND** 用户在同一意图输入框提交任意自由文本并带回该 `conversation_id`
- **THEN** 系统 SHALL 在 pending 选项语境下解析该文本

#### Scenario: Unique child resolved from free text

- **WHEN** pending 消歧存在
- **AND** 用户文本唯一匹配某一子选项（名称、`extra_names` 或序号）
- **THEN** 系统 SHALL 清 pending
- **AND** SHALL 以该叶子事件作为喂养意图结果
- **AND** MAY 在此后触发数据飞轮写入

#### Scenario: Ambiguous reply asks again

- **WHEN** pending 消歧存在
- **AND** 用户文本匹配到多个子选项
- **THEN** 系统 SHALL 保持 pending
- **AND** SHALL 再次返回澄清问句与选项（可缩小）

#### Scenario: Explicit reject clears pending

- **WHEN** pending 消歧存在
- **AND** 用户文本为明确拒绝词（如取消、不是、算了）
- **THEN** 系统 SHALL 清 pending
- **AND** SHALL NOT 落库父事件或任意子事件

#### Scenario: Any other reply treated as new intent

- **WHEN** pending 消歧存在
- **AND** 用户文本既非唯一选项命中、亦非明确拒绝、亦非多选项模糊命中
- **THEN** 系统 SHALL 清 pending
- **AND** SHALL 将本句作为新意图重新执行完整意图流程
- **AND** SHALL NOT 因「非法回复」而卡死在消歧状态

### Requirement: Flywheel only after unique leaf resolution

数据飞轮 MUST 仅在消歧成功并落到唯一叶子事件之后写入；父事件 MUST NOT 写入飞轮。消歧中途的短回复（如序号）MUST NOT 单独作为用户表达入库。

#### Scenario: Flywheel writes after leaf chosen

- **WHEN** 消歧成功得到唯一叶子 `event_id`
- **AND** 消歧前触发父命中的用户原话适合作为该叶子的表达样本
- **THEN** 系统 MAY 调用飞轮将该表达关联到该叶子事件

#### Scenario: Parent never enters flywheel

- **WHEN** 匹配或分类结果为父事件
- **THEN** 系统 MUST NOT 将父事件作为飞轮写入目标
---

### Requirement: 确认查父后按 op 展开不得改消歧

当 pending 为查记录确认（`op=read`）且待确认事件为父事件，用户肯定后系统 MUST 清 pending，MUST 递归展开该父下全部叶子并拉史播报，MUST NOT 创建 `parent_disambiguation` pending。当 pending 为 create/update/delete 且目标为父，系统 MUST 仍进入父事件消歧。

#### Scenario: Confirm query diaper expands leaves
- **WHEN** pending 为查询父事件「换尿布」且用户回复确认
- **THEN** 系统 SHALL 查询其子孙叶子（如尿尿、拉屎）的历史
- **AND** SHALL NOT 再问用户选择尿尿或拉屎

#### Scenario: Confirm create parent still disambiguates
- **WHEN** pending 为记录父事件「换尿布」且用户回复确认或纠正到该父
- **THEN** 系统 SHALL 进入子事件消歧
- **AND** SHALL NOT 以父事件落库

### Requirement: 段级 create 命中父事件须消歧

段多维事件维命中父事件且该段 `op` 为 create/update/delete（喂养落库类）时，系统 MUST 进入子事件消歧，MUST NOT 以父事件 id 直接落库。

#### Scenario: 换尿布段 create
- **WHEN** 段文本为「换尿布了」且事件维命中父事件「换尿布」，op 为 create
- **THEN** 系统 SHALL 返回尿尿/拉屎（或字典子事件）选项与澄清问句
- **AND** SHALL NOT 直接写入父事件历史行

### Requirement: 段级 read 命中父事件须展开叶子

段多维命中父事件且 `op` 为 read 时，系统 MUST 在确认查史后按既有规则展开子孙叶子拉史播报，MUST NOT 改为选叶子消歧。

#### Scenario: 今天换尿布几次
- **WHEN** 段为查史且事件为父「换尿布」
- **THEN** 系统 SHALL 查询其子孙叶子历史
- **AND** SHALL NOT 要求用户先选尿尿或拉屎才能查
---

### Requirement: Parent point query picks the leaf with the latest start

当本段是查记录点查且事件为父节点时，系统 MUST 在该父的全部可落库子孙叶子中选定一个叶子，且 MUST NOT 为此调用猜叶子模型。系统 MUST 为每个叶子取其开始时间最近的一条历史，再选取这些条里开始时间最大的叶子。开始时间相同则 MUST 选取子孙列表中更靠前的叶子。选中结果 MUST 视为历史选定，不得把整句写入该叶子的说法飞轮。

#### Scenario: Latest child record becomes the event

- **WHEN** 用户点查「上一次喂养是什么时候」，喂养是父事件，其子事件中配方奶的最近开始时间晚于其它子事件
- **THEN** 本轮事件 MUST 定为配方奶
- **AND** MUST NOT 调用猜叶子模型

### Requirement: No child history asks for the event name

当这些子孙叶子在本次拉取中都没有历史记录时，系统 MUST 打断并确认，问句 MUST 只列出子事件名。系统 MUST NOT 继续播报，也 MUST NOT 调用猜叶子模型。父下没有子孙叶子时 MUST 保持原有未识别结果。

#### Scenario: Empty child history asks by name

- **WHEN** 用户点查父事件「喂养」，其子孙叶子在历史中都没有记录，叶子名为配方奶、母乳、辅食
- **THEN** 系统 MUST 向用户确认，问句包含这些叶子名
- **AND** MUST NOT 调用猜叶子模型

### Requirement: Non-point parent resolution stays unchanged

父事件出现在记一笔、修改、删除，或事件仍未识别、存在多个消歧候选时，系统 MUST 保持原有猜测或确认路径。

#### Scenario: Unresolved event still uses the existing guess

- **WHEN** 点查句子没有命中任何事件名
- **THEN** 系统 MUST 继续原有的未识别猜测路径
---

### Requirement: Normalized hard-match before LLM fallback

系统在 pending 续聊解析用户自由文本时，MUST 先对文本做轻量归一化（去除首尾空白、剥离句末标点 `。．.!！?？`、英文大小写折叠），再按现有顺序尝试硬匹配：子名/`extra_names` → 序号 → 拒绝词 →（仅当 `pending.kind` 为 `leaf_confirm` 时）肯定词。硬匹配唯一命中时 MUST NOT 调用澄清 LLM。

#### Scenario: Affirmative with trailing period resolves on hard match

- **WHEN** 存在 `leaf_confirm` pending
- **AND** 用户回复归一化后等于肯定词表中的词（例如原文为「是的。」）
- **THEN** 系统 SHALL 确认当前叶子并清 pending
- **AND** SHALL NOT 调用澄清 LLM

#### Scenario: Compound affirmative misses hard match

- **WHEN** 存在 pending
- **AND** 用户回复为复合句（例如「是的，喂了30毫升」）导致硬匹配未命中
- **THEN** 系统 SHALL 调用带 pending 语境的澄清 LLM 进行解析

### Requirement: LLM clarification actions for pending replies

硬匹配未命中时，系统 MUST 调用澄清 LLM，并注入 pending 的 `kind`、澄清问句、`options` 与消歧前原话。LLM MUST 返回下列动作之一：`confirm`、`select`、`correct`、`reject`、`new_intent`、`ask_again`。系统 MUST 按动作更新会话与喂养结果，MUST NOT 在硬匹配 miss 后无条件清 pending 当新意图。

#### Scenario: Confirm with quantity overwrite

- **WHEN** pending 为 `leaf_confirm`
- **AND** LLM 返回 `confirm` 且带 `quantity`
- **THEN** 系统 SHALL 以该 quantity **覆盖** pending 原有 quantity
- **AND** SHALL 清 pending 并以该叶子作为喂养结果返回

#### Scenario: Select child option in parent disambiguation

- **WHEN** pending 为 `parent_disambiguation`
- **AND** LLM 返回 `select` 且指向 options 中某一叶子
- **THEN** 系统 SHALL 清 pending
- **AND** SHALL 以该叶子作为喂养结果（若同时带 quantity 则覆盖写入结果）

#### Scenario: Bare yes under parent disambiguation asks again

- **WHEN** pending 为 `parent_disambiguation` 且存在多个子选项
- **AND** 用户仅表达笼统肯定且未指定选项
- **THEN** 系统 SHALL 保持 pending（`ask_again`）
- **AND** SHALL NOT 落库任一子事件或父事件

#### Scenario: Off-topic becomes new intent

- **WHEN** LLM 返回 `new_intent`
- **THEN** 系统 SHALL 清 pending
- **AND** SHALL 将本句作为新意图重新执行完整意图流程

### Requirement: Correct to named leaf lands directly

当 LLM（或等价解析）判定用户否定当前猜想并改选到事件字典中的某一**叶子**事件时，系统 MUST 清旧 pending，MUST 直接以该叶子作为喂养结果落地，MUST NOT 再强制进入一轮 `leaf_confirm`。若目标为**父**事件，系统 MUST 进入父事件消歧 pending，MUST NOT 落库父事件。

#### Scenario: Correct to leaf finalizes immediately

- **WHEN** 存在澄清 pending（例如误确认「奶粉」）
- **AND** 用户回复表达纠正到另一叶子（例如「不是的，是母乳」）且该事件为叶子
- **THEN** 系统 SHALL 清旧 pending
- **AND** SHALL 直接返回该叶子的喂养意图结果
- **AND** SHALL NOT 再次发送「您是要记录「母乳」吗」类确认问句

#### Scenario: Correct to parent forces disambiguation

- **WHEN** 用户纠正目标事件为父事件
- **THEN** 系统 SHALL 清旧 pending
- **AND** SHALL 创建针对该父事件子选项的 `parent_disambiguation` pending
- **AND** SHALL NOT 以父事件落库

### Requirement: Flywheel uses pre-disambiguation utterance on final leaf

数据飞轮 MUST 仅在最终唯一叶子落地后写入；写入表达 MUST 为消歧/确认前的用户原话（`pending.original_utterance`），MUST NOT 将复合澄清回句单独作为用户表达入库。对已被用户否定的旧向量命中，系统 MUST NOT 递增其 `success_count`。父事件 MUST NOT 写入飞轮。

#### Scenario: Flywheel after correct-to-leaf

- **WHEN** 用户纠正后直接落到叶子事件
- **THEN** 系统 MAY 将消歧前原话作为该叶子的用户表达写入飞轮
- **AND** SHALL NOT 对旧错误匹配的 `matched_vector_id` 递增 `success_count`

#### Scenario: Compound reply text not stored as expression

- **WHEN** 用户以「是的，喂了30毫升」确认并落地
- **THEN** 飞轮写入的表达 SHALL 为 pending 中的消歧前原话
- **AND** SHALL NOT 以「是的，喂了30毫升」作为表达入库

### Requirement: LLM infrastructure failure keeps pending

当澄清 LLM 超时、返回非 JSON 或缺少合法动作字段时，系统 MUST 保持现有 pending，MUST 以再问（`ask_again`）响应，MUST NOT 清 pending，MUST NOT 落库。

#### Scenario: Timeout asks again

- **WHEN** 硬匹配未命中且澄清 LLM 调用超时或失败
- **THEN** 系统 SHALL 保持 pending
- **AND** SHALL 再次返回澄清问句（或等价再问提示）
- **AND** SHALL NOT 将本句当作新意图冷启动
---
---

### Requirement: Point-query speak policy uses local rules before the flywheel

点查播报在查询飞轮或调用播报模型之前 MUST 先匹配本地规则。句中含「上次」「上一次」或「最近一次」时，系统 MUST 采用 `prefer_completed` 与 `in_progress`。不含这些词但含「多久了」或「多长时间了」时，系统 MUST 采用 `latest` 与 `elapsed`。规则命中时系统 MUST NOT 查询播报飞轮，也 MUST NOT 调用播报模型。规则未命中时 MUST 保持先飞轮、再模型的顺序。

#### Scenario: Last feeding time skips the speak model

- **WHEN** 用户说「上一次配方奶是什么时候」且本轮已是点查
- **THEN** 播报策略 MUST 为优先已完成、进行中只说正在进行
- **AND** MUST NOT 调用查史点查播报策略模型

#### Scenario: Elapsed duration stays on the latest row

- **WHEN** 用户说「睡了多久了」且本轮已是点查
- **THEN** 播报策略 MUST 为最近一条、进行中报已持续多久
- **AND** MUST NOT 判成优先已完成

#### Scenario: Prior session duration is not an elapsed query

- **WHEN** 用户说「上次睡眠多久」且本轮已是点查
- **THEN** 播报策略 MUST 为优先已完成、进行中只说正在进行
---

### Requirement: Demote Q&A quality when a fast-path answer is rejected

When implicit feedback is `rejected` and the prior suggestion recorded a non-empty `qa_match_id`, the system SHALL decrease that Q&A entry's quality_score (same direction as negative knowledge feedback). Missing or unknown ids SHALL NOT abort the main flow.

#### Scenario: Reject after QA hit lowers quality
- **WHEN** the prior turn was a Q&A fast-path hit with `qa_match_id` set and the user rejects it
- **THEN** the system updates that Q&A document's quality_score downward

#### Scenario: Reject without qa_match_id skips QA demotion
- **WHEN** rejection occurs but `qa_match_id` is empty
- **THEN** the system does not attempt Q&A quality update for that reason and continues
---

### Requirement: Parent with no data SHALL try the most recent child once

When the spoken target is a parent event and the parent has no usable information, the system MUST try descendant events and MUST stop at the single descendant that has the most recent usable information. It MUST NOT continue after that hit, and MUST NOT pick an arbitrary catalog order. For history, usable information means history rows. For predict, usable information means a hot-path anchor or appointment next time, not an insufficient-sample message.

#### Scenario: Parent history falls through to latest child

- **WHEN** 用户查父事件且父侧没有历史行但其下某子事件有行
- **THEN** 系统 SHALL 用最近有记录的那个子事件作答
- **AND** MUST NOT 再试其余子事件

### Requirement: Child with no data SHALL try its parent once

When the spoken target is a child event and the child has no usable information, the system MUST retry once using that child's parent and MUST NOT walk sibling events. If the parent also has no usable information, the system MUST continue the existing miss or fallback path. Kin retries MUST NOT by themselves write a miss-inbox record.

#### Scenario: Formula predict uses feeding parent anchor

- **WHEN** 用户问配方奶下次时间且子事件没有锚点但其父事件喂养有可用预计锚点
- **THEN** 系统 SHALL 用父事件锚点作答
- **AND** MUST NOT 仅因子事件未命中就进入样本不足或估不准兜底
---

### Requirement: Remark detail check strips filler and child references

备注是否还有明细时，系统 MUST 在剥掉事件片段、钟点、数量、时段词和记一笔套话之后，再剥掉备注废话词。废话词 MUST 至少包含：还是、就是、然后、那个、这个、其实、反正、孩子、宝宝。这些词 MUST 定义在非事件规则名词模块中，并参与备注视图的近音转换。剥完没有剩余文字时，系统 MUST 将备注视为空，且 MUST NOT 查备注飞轮、MUST NOT 调用备注模型、MUST NOT 记备注缺口。

#### Scenario: Filler alone does not call the remark model

- **WHEN** 段原文为「还是拉屎了。」，事件名是「拉屎」，剥掉事件名、套话和「还是」后没有剩余文字
- **THEN** 备注 MUST 为空
- **AND** 系统 MUST NOT 调用备注模型

#### Scenario: Real detail still reaches the remark path

- **WHEN** 段原文在剥掉废话词之后仍含「有点凉」
- **THEN** 系统 MUST 继续现有备注飞轮与模型路径

### Requirement: Baby nickname is stripped for the current device

备注明细判断 MUST 用本段 `device_no` 读取宝宝画像中的 `babyName`，并在同一轮剥离中字面删除该昵称。一个字的昵称也 MUST 删除。画像没有 `babyName` 或读取失败时，系统 MUST 仍剥离固定废话词和「孩子」「宝宝」，且 MUST NOT 因此失败整段解析。昵称 MUST NOT 写入规则名词模块。

#### Scenario: Nickname is removed before the empty check

- **WHEN** 当前设备画像的 `babyName` 为「豆豆」，段原文剥掉事件名后只剩「还是豆豆」
- **THEN** 备注 MUST 为空
- **AND** 系统 MUST NOT 调用备注模型

#### Scenario: Missing profile still strips static child words

- **WHEN** 宝宝画像读取失败，段原文剥掉事件名后只剩「宝宝」
- **THEN** 备注 MUST 为空
- **AND** 系统 MUST NOT 调用备注模型
---

### Requirement: Empty detail skips remark flywheel and model

事件已定且别名没有备注时，系统 MUST 先判断段原文在去掉已定事件名、已解析数量和记一笔套话之后是否还有明细。没有剩余描述时，备注 MUST 为空字符串。此时系统 MUST NOT 查询备注飞轮，MUST NOT 调用备注模型，也 MUST NOT 把空备注写入飞轮。仍有描述时 MUST 保持先飞轮、再模型的顺序。别名已经带备注时 MUST 保持跳过模型。

#### Scenario: Quantity-only create has no remark

- **WHEN** 用户说「吃了120配方奶」，事件为配方奶，数量为 120
- **THEN** 备注 MUST 为空
- **AND** MUST NOT 调用备注抽取模型

#### Scenario: Leftover description still uses the remark path

- **WHEN** 用户说「吃了120配方奶有点凉」，事件为配方奶
- **THEN** 系统 MUST 继续备注飞轮，未命中再调用备注模型
---

### Requirement: Non-timer update SHALL stay update

When the intent rail is already update and the resolved event is not a timer (`event_type` is not `time`), the item operation MUST remain `update`. The system MUST NOT change that item to `create` because the utterance contains an end cue (such as 结束, 停了, or 好了) or because an end time is present or absent. A non-timer item that still arrives as `end` at persist time MUST be stored as `update`, not as a new record.

非计时且轨已是更新时 MUST 只走更新。结束词或有没有结束时间 MUST NOT 把它改成新建。

#### Scenario: Formula amount change with an end-like word

- **WHEN** 用户要修改配方奶一类非计时事件，轨已是更新，句子里含有「好了」或「结束」
- **THEN** 落库子操作 MUST 为 `update`，MUST NOT 为 `create` 或 `end`

#### Scenario: End leaked to persist

- **WHEN** 非计时事件的子操作在进入落库收集时仍是 `end`，且轨是更新
- **THEN** 收集结果 MUST 改成 `update`，MUST NOT 写成新建

### Requirement: Open-timer rewrite SHALL apply only to timer events

The rewrite that turns an `end` item into a create when no in-progress row exists MUST run only for timer leaves (`event_type=time`). Non-timer items MUST NOT be queried or rewritten by that path. For a timer leaf, an in-progress row MUST keep `end`, and the absence of an in-progress row MUST still allow the existing closed-interval create path.

没有进行中就改成补记，MUST 只发生在计时事件上。

#### Scenario: Timer still ends or backfills

- **WHEN** 计时事件子操作是 `end`，且当前没有进行中的同一事件
- **THEN** 系统 MUST 仍可按现有规则转成补记新建，或在有进行中时保持结束

#### Scenario: Non-timer skips the open check

- **WHEN** 非计时事件轨已是更新
- **THEN** 系统 MUST NOT 因查不到进行中记录而把该子项改成 `create`
---
