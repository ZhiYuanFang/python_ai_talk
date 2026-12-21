# feeding-history

## Purpose

喂养历史查询、筛选、日汇总播报与可读时间问答的行为规格。 History read/speak surfaces used by intent and clinic flows.

<!-- migrated-from: event-resolve-history-guess, history-daily-context-speak, history-filter-api, history-missing-event-guess, history-query, history-remark-filter, history-time-readable-qa, intent-history-query, intent-python-history-crud, shared-feeding-history-compact, spoken-history-day-label -->

## Requirements

### Requirement: 事件解析用附近历史猜测叶子

当事件解析结果不是「无需确认的唯一叶子」时，系统 MUST 在 `resolve_event` 内用附近历史猜测一个叶子事件。触发范围 MUST 包含父事件、完全未识别、多个候选、软确认。查记录、预测、新增、修改、删除与结束计时 MUST 共用该步骤，MUST NOT 为查记录或预测单独跳过。

附近历史 MUST 为最近有限条（约二十条），MUST NOT 按原话目标时刻无界拉取。父事件时允许集合 MUST 仅为该父的子孙叶子。完全未识别时允许集合 MUST 仅为这些历史行里出现且存在于目录的叶子。多候选与软确认时允许集合 MUST 仅为本轮候选。模型返回空或允许集合之外的编号时，系统 MUST 视为没猜中。

已经是无需确认的唯一叶子时，系统 MUST NOT 再猜测，事件说法飞轮 MUST 保持原行为。

#### Scenario: 父事件猜中子孙后不再消歧

- **WHEN** 解析命中父事件，且模型在该父子孙中选定一个叶子
- **THEN** 本段事件 MUST 为该叶子
- **AND** MUST NOT 再进入父事件消歧

#### Scenario: 多候选只许在候选内选择

- **WHEN** 别名、备注反查或软确认给出多个候选
- **AND** 模型选中其中一个候选叶子
- **THEN** 系统 MUST 按该叶子继续
- **AND** MUST NOT 改选候选列表之外的事件

#### Scenario: 没猜中则保持原路径

- **WHEN** 历史猜测没有得到允许集合内的叶子
- **THEN** 父事件、多候选与软确认 MUST 仍问人
- **AND** 完全未识别 MUST 仍返回无法识别
- **AND** 查记录在事件编号仍为空时 MUST 仍可走不超过二十字的答话猜测

### Requirement: 猜中后的执行与删除确认

历史猜测猜中叶子后，查记录、预测、新增、修改与结束计时 MUST 直接按该叶子继续，MUST NOT 再为该次猜测发起确认。删除 MUST NOT 在当轮落库，MUST 先发起叶子确认并在问句中点出猜中的事件名；用户同意后 MUST 才删除，用户拒绝后 MUST 取消且不删除。

#### Scenario: 新增猜中后直接记录

- **WHEN** 本段为新增且历史猜测选定一个叶子
- **THEN** 系统 MUST 按该叶子执行新增
- **AND** MUST NOT 先追问是哪个事件

#### Scenario: 删除猜中后先确认

- **WHEN** 本段为删除且历史猜测选定一个叶子
- **THEN** 系统 MUST 先询问是否删除该事件
- **AND** 用户同意前 MUST NOT 落库删除

### Requirement: 历史猜测不写事件说法飞轮

凡事件来自历史猜测，系统 MUST NOT 把本句写入事件说法飞轮。删除经用户确认后执行成功时，系统 MUST NOT 补写该事件说法。数量、时间与备注飞轮 MUST NOT 因本标记被关闭。

#### Scenario: 猜中执行后不入库短说法

- **WHEN** 叶子由历史猜测选定且本段执行成功
- **THEN** 系统 MUST NOT 调用事件说法飞轮写入

#### Scenario: 删除确认成功仍不入库短说法

- **WHEN** 用户同意删除一个由历史猜测选定的叶子且删除成功
- **THEN** 系统 MUST NOT 把确认前原话写入事件说法飞轮
---

### Requirement: Daily non-count history SHALL answer by utterance context

When a read-record turn uses daily history mode and the utterance is not a count question (几次 or 多少次), the system MUST NOT return the raw local summary plus flow lines as the user-facing answer. The system SHALL select a preset context strategy when the utterance matches one: food-list contexts (吃了哪些 or 吃了什么) MUST answer with food or remark names only; amount contexts (喝了多少) MUST answer with an aggregated quantity only; comparison contexts (和昨天比 or 比昨天) MUST answer with.

#### Scenario: Food list does not dump flow

- **WHEN** 用户问这周吃了哪些辅食且进入日汇总查史且有记录
- **THEN** 用户回答 MUST 列出吃过的内容或备注
- **AND** MUST NOT 以本地摘要标题加逐日流水作为整段回答

#### Scenario: Count question unchanged

- **WHEN** 用户问昨天吃了几次辅食且进入日汇总查史
- **THEN** 系统 SHALL 仍以次数句作答
- **AND** MUST NOT 改为食物列表或模型自由发挥

### Requirement: Uncovered daily context SHALL use LLM and a rule gap

When daily non-count mode does not match a preset context strategy, the system MUST produce the user answer with an LLM grounded on the compact history and the utterance, MUST NOT invent records absent from that history, and MUST record a rule gap in a history-speak context dimension distinct from the miss inbox. The gap record MUST include the utterance so a later rule can cover that context.

#### Scenario: Unknown daily phrasing records a gap

- **WHEN** 日汇总非次数问对不上吃了哪些、喝了多少、和昨天比等预设语境
- **THEN** 系统 SHALL 用模型基于紧凑历史作答
- **AND** MUST 写入规则缺口且维度不是覆盖缺口
---

### Requirement: Go 侧新增历史记录筛选 API

go_ai_talk 的 history-service SHALL 新增 `/device/history/api/filter` 接口，支持按事件ID列表和时间范围筛选历史记录。

#### Scenario: 按事件ID筛选
- **WHEN** 请求 GET /device/history/api/filter?deviceNo=xxx&eventIds=1,2
- **THEN** 接口 SHALL 返回设备 xxx 的所有 eventId 为 1 和 2 的记录
- **AND** 忽略其他类型的记录

#### Scenario: 按时间范围筛选
- **WHEN** 请求 GET /device/history/api/filter?deviceNo=xxx&startTime=1234567890000&endTime=1234567900000
- **THEN** 接口 SHALL 返回设备 xxx 在指定时间范围内的所有历史记录

#### Scenario: 组合筛选（事件ID + 时间范围）
- **WHEN** 请求 GET /device/history/api/filter?deviceNo=xxx&eventIds=1&startTime=1234567890000&endTime=1234567900000
- **THEN** 接口 SHALL 返回设备 xxx 在指定时间范围内的 eventId 为 1 的记录

#### Scenario: 限制返回数量
- **WHEN** 请求 GET /device/history/api/filter?deviceNo=xxx&limit=10
- **THEN** 接口 SHALL 返回设备 xxx 的最多 10 条历史记录

#### Scenario: 无参数（返回全部）
- **WHEN** 请求 GET /device/history/api/filter?deviceNo=xxx
- **THEN** 接口 SHALL 返回设备 xxx 的所有历史记录（不超过默认 limit）

#### Scenario: 无效设备号
- **WHEN** 请求 GET /device/history/api/filter?deviceNo=
- **THEN** 接口 SHALL 返回 HTTP 400 错误，提示 "deviceNo 不能为空"

#### Scenario: 不存在的设备号
- **WHEN** 请求 GET /device/history/api/filter?deviceNo=nonexistent
- **THEN** 接口 SHALL 返回空列表，不报错

#### Scenario: 无效事件ID
- **WHEN** 请求 GET /device/history/api/filter?deviceNo=xxx&eventIds=99999
- **THEN** 接口 SHALL 返回空列表，不报错

### Requirement: API 返回格式

接口返回的 JSON 格式 SHALL 与现有 `/device/history/api/list` 接口的 list 字段格式一致。

#### Scenario: 返回格式一致性
- **WHEN** 调用 /device/history/api/filter 接口
- **THEN** 返回的 list 数组中每个元素 SHALL 包含 id、deviceNo、eventId、eventName、eventNumber、eventUnit、startTime、endTime、remark 字段
- **AND** 字段类型 SHALL 与 /device/history/api/list 接口一致
---

### Requirement: filter 支持 ignoreTimeRange 强制忽略时间窗

Python 调用的 Go `GET /device/history/api/filter` SHALL 接受可选查询参数 `ignoreTimeRange`。未传或为假时，时间筛选语义 MUST 与现网一致（调用方传入的正数 `startTime`/`endTime` 施加对应条件）。为真时，服务端 MUST 完全忽略请求中的 `startTime` 与 `endTime`（即使均为正数）；`deviceNo`、`eventIds`、`remark`、`limit` 与既有排序 MUST 保持不变。本参数为 additive 扩展，MUST NOT 改变未传参时的旧行为。

#### Scenario: 未传 ignoreTimeRange 时沿用时间窗

- **WHEN** Python 调用 filter 且未传 `ignoreTimeRange`，并传入正数 `startTime`/`endTime`
- **THEN** 结果 MUST 仍受该时间窗约束（与开关上线前一致）

#### Scenario: ignoreTimeRange 为真时忽略已填时间

- **WHEN** Python 以 `ignoreTimeRange=true` 调用 filter，且同时传入非零 `startTime` 与/或 `endTime`
- **THEN** 返回结果 MUST NOT 因这些时间参数被过滤
- **AND** `eventIds`、`remark`、`limit` 筛选 MUST 仍生效
---

### Requirement: Missing event id SHALL guess from window history without asking

When a read-record speak path has no event id, the system MUST NOT ask the user which event to query. It MUST load history for the already resolved time window across events. When the turn is a point query, or the window is empty under an ignore-time point query, it MUST load a point-style recent slice across events and MUST NOT fetch an unbounded full history. An LLM MUST answer in no more than 20 Chinese characters using only that history. The system MUST NOT write an.

#### Scenario: No event id uses short LLM answer

- **WHEN** 查史播报没有事件编号且已有时间窗或点查最近范围
- **THEN** 系统 MUST NOT 回复请先说明要查哪个事件
- **AND** 用户回答 MUST 不超过二十个字
- **AND** MUST 记规则缺口且不写事件说法飞轮

### Requirement: Clarification and empty rows SHALL stay unchanged

Parent or leaf disambiguation and soft confirmation MUST still ask the user. Segment failure that cannot align an event name MUST still use the existing unresolved-event miss path. When an event id exists but that event has no rows, the system MUST keep the no-record answer and MUST NOT switch to the all-events guess.

#### Scenario: Disambiguation still asks

- **WHEN** 一句话对上多个事件需要消歧
- **THEN** 系统 MUST 仍向用户确认是哪一个
- **AND** MUST NOT 改走无事件编号的二十字猜测

#### Scenario: Known event with no rows

- **WHEN** 事件编号已对齐但该事件在窗内没有记录
- **THEN** 系统 SHALL 表示没有相关记录
- **AND** MUST NOT 改拉全部事件再猜测
---

### Requirement: 历史查询接口

系统 SHALL 在意图分析接口中支持历史查询场景，当识别到历史查询意图时，检索并返回相关历史记录。

#### Scenario: 查询特定类型记录
- **WHEN** 用户输入"今天喝了多少奶粉"，意图分析结果为 search
- **THEN** 系统检索今天的奶粉喂养记录并返回

#### Scenario: 查询所有记录
- **WHEN** 用户输入"查看所有记录"，意图分析结果为 search
- **THEN** 系统检索所有类型的历史记录并返回

#### Scenario: 查询最近记录
- **WHEN** 用户输入"上次喂奶是什么时候"，意图分析结果为 search
- **THEN** 系统检索最近一条喂养记录并返回

### Requirement: 历史记录格式化

系统 SHALL 将历史记录格式化为自然语言文本返回给用户。

#### Scenario: 格式化单条记录
- **WHEN** 系统检索到单条历史记录
- **THEN** 系统将记录格式化为自然语言文本（如"上次喂奶是今天上午10点，喂了120ml奶粉"）

#### Scenario: 格式化多条记录
- **WHEN** 系统检索到多条历史记录
- **THEN** 系统将记录分组汇总，格式化为自然语言文本

### Requirement: LLM 总结历史

系统 SHALL 使用 LLM 对历史记录进行总结，生成自然语言回答。

#### Scenario: 总结今日喂养
- **WHEN** 用户询问"今天吃了多少"
- **THEN** 系统检索今天的喂养记录，使用 LLM 生成总结回答

#### Scenario: 总结一周喂养
- **WHEN** 用户询问"最近一周的喂养情况"
- **THEN** 系统检索最近一周的喂养记录，使用 LLM 生成总结回答
---

### Requirement: 点查按 LLM 的 ignore_time_range 拉史

当意图走查记录模板播报（`speak_history`）且子项 `op=read` 时，系统 SHALL 读取该子项的 `ignore_time_range`（缺省或 false 视为不忽略）。为真时，调用 `get_filtered_history_events` MUST 传入 `ignore_time_range=True`，以便 Go filter 忽略 LLM 猜测的时间窗；为假时 MUST NOT 打开该开关，并 MUST 继续使用该子项经 `resolve_window` 得到的 unix 起止（若有）。系统 MUST NOT 用服务端用户话术启发式覆盖 LLM 对该字段的判定。备注反查拉史 MUST NOT 默认打开该开关。

#### Scenario: 上一次点查忽略时间窗

- **WHEN** 用户问「上一次 AD 是什么时候」，分类给出 `op=read` 且 `ignore_time_range=true`，并可能带有非零 `start_time`/`end_time`
- **THEN** `speak_history` MUST 以 `ignore_time_range=True` 调用 filter
- **AND** 播报 MUST 基于无时间过滤（仍受 eventIds/remark/limit）返回的记录做点查模板

#### Scenario: 明确区间查询不忽略

- **WHEN** 用户问「今天喝了多少奶」，分类给出 `op=read`、`ignore_time_range` 为 false 或缺省，并带有当天 unix 窗
- **THEN** `speak_history` MUST NOT 传 `ignore_time_range=True`
- **AND** filter MUST 仍按该时间窗筛选

#### Scenario: 备注反查不打开忽略开关

- **WHEN** `resolve_remark_event` 调用 filter 做备注专名反查
- **THEN** 该次调用 MUST NOT 设置 `ignoreTimeRange=true`
---

### Requirement: filter 支持备注模糊且与事件 AND

`GET /device/history/api/filter` SHALL 增加可选 `remark` 查询参数。当 `remark` 去空白后非空时，系统 SHALL 在既有 deviceNo / eventIds / 时间窗 / limit 条件上 **AND** `remark LIKE %keyword%`（先转义 `%` 与 `_`）。`history.remark` MUST 保持可空；NULL 与空串表示无备注，模糊条件 MUST 排除这些行。系统 MUST NOT 把 `remark` 列改为 `NOT NULL`。

#### Scenario: 事件加备注正式点查
- **WHEN** 客户端以 `deviceNo`、`eventIds` 为营养品 id、`remark=AD`、有效 Unix 窗调用 filter
- **THEN** 返回行 SHALL 均为该事件且备注包含 AD
- **AND** 备注为 NULL 或空串的行 MUST NOT 出现

#### Scenario: 无备注参数行为不变
- **WHEN** 客户端不传 `remark` 或传空串
- **THEN** 筛选行为 SHALL 与加字段前一致（不按备注过滤）

### Requirement: 无事件 ID 的备注查询仅作探针

当 `remark` 非空且 `eventIds` 为空时，该请求 SHALL 视为备注探针：`limit` MUST 被限制为不超过 20（调用方更小则取其值），建议带时间窗。该路径用于定事件，MUST NOT 作为把全量原始史注入 LLM 的借口。

#### Scenario: 探针有上限
- **WHEN** 客户端以 `remark=AD`、`eventIds` 空、`limit=100` 调用 filter
- **THEN** 系统 SHALL 最多返回 20 条
- **AND** 结果按 id 倒序

### Requirement: 字典外词经备注探针定为已知事件

当用户所说名称经字典匹配（含简称/进行态对应）仍无法落到表内事件时，系统 MUST NOT 将其当作新事件类型。 系统 SHALL 在**意图分类完成之后**，由意图图条件路由仅在存在「有 `event_name`、无 `event_id`」槽位时进入备注反查步骤； 无上述未定槽位时 MUST NOT 调用备注反查 HTTP。 备注反查实现 MUST 专注反查与写回/消歧/无法识别，MUST NOT 以「无槽位空返回」作为跳过反查的主门控（主门控在分类后条件边）。 系统 MUST NOT 在分类前做备注探针，MUST NOT 把备注探针摘要或原始历史行注入分类 prompt。 系统 MUST NOT 用本地查询句正则决定是否反查或是否为 read。 系统 MUST NOT 用常识将表外专名改写成某字典类别事件后再跳过反查（实现上：字典未命中才反查；

#### Scenario: 上一次吃的 AD
- **WHEN** 用户问「上一次什么时候吃的 AD」且分类将事件名保留为 AD（或等价字典外专名），近窗备注含 AD 的记录均落在营养品
- **THEN** 备注反查后结果 SHALL 使用字典名「营养品」与对应 `event_id`，且 `remark_keyword` 为 AD
- **AND** 确认文案 SHALL 询问是否查询上一次吃的营养品（按备注 AD）
- **AND** 确认前 MUST NOT 把全类型原始 history 注入分类 prompt
- **AND** 确认后正式 filter SHALL 带营养品 `eventIds` 与 `remark=AD`

#### Scenario: 多命中消歧
- **WHEN** 备注反查命中两个及以上不同字典叶子（例如营养品与药品均含备注 AD）
- **THEN** 系统 SHALL 发起消歧，选项为这些叶子的字典名
- **AND** SHALL NOT 静默选取出现次数最多的叶子
- **AND** 消歧完成前 MUST NOT 正式拉史或落库

#### Scenario: 零命中无法识别
- **WHEN** 备注反查近窗无命中（含用户首次说「记一下 AD」且历史备注从未出现 AD）
- **THEN** 系统 SHALL 反馈无法识别对应的事件
- **AND** MUST NOT 设置 `is_new_event` 并创建 AD 事件类型
- **AND** MUST NOT 用常识猜测「营养品」等字典事件并进入可落库确认

#### Scenario: 光说 AD 先分类再反查
- **WHEN** 用户只说「AD」且无 pending
- **THEN** 系统 SHALL 先由分类决定 `op`（记录或查询等）
- **AND** 因 AD 不在字典，SHALL 由分类后条件边进入备注反查
- **AND** SHALL NOT 直接建新事件或拉全量史
- **AND** SHALL NOT 在分类前因缺少「上一次」等字样而跳过反查路径的可用性（反查触发条件是字典未命中名称槽位，不是查询句式）

#### Scenario: 已定事件名不调备注反查
- **WHEN** 分类完成且所有相关槽位已有 `event_id`（或无事件名槽位）
- **THEN** 系统 MUST NOT 因本轮分类结果调用备注反查 filter
- **AND** SHALL 按确认与 `op` 继续后续路径

### Requirement: 可复制 DDL 不改变备注可空

兄弟仓 SHALL 提供可手工执行的 SQL 文件，为 `history` 增加支撑 filter 的复合索引，并可选增加备注 FULLTEXT（ngram）。该脚本 MUST NOT 将 `remark` 改为 `NOT NULL`。运维复制执行；应用启动 MUST NOT 自动改表。

#### Scenario: SQL 保持可空
- **WHEN** 运维阅读并执行该 SQL
- **THEN** 脚本中 SHALL 明确 remark 保持可空
- **AND** SHALL NOT 包含把 remark 改为 NOT NULL 的语句

### Requirement: 表内活动简称与进行态须优先字典匹配

在备注反查之前，系统 SHALL 尝试将用户或分类给出的名称匹配到事件字典：精确名、互相包含，以及对常见进行态前缀（如「正在」「在」）剥离后再包含匹配。匹配成功时 MUST 使用字典真名与 id，MUST NOT 再对该名称做备注反查。

#### Scenario: 正在爬对应爬练习
- **WHEN** 字典含叶子「爬练习」，用户输入含「正在爬」且分类成功或规则匹配成功
- **THEN** 结果 SHALL 使用事件「爬练习」及其 `event_id`
- **AND** 本轮 MUST NOT 仅因字面「正在爬」不在表内而调用备注反查
- **AND** MUST NOT 将「正在爬」列为无法识别

### Requirement: Unrecognized miss names are deduplicated

当备注反查零命中并反馈无法识别时，系统 SHALL 对写入用户可见文案以及 `missing_events` 的专名列表做保序去重。同一专名因顶层 `event_name` 与 `events[]` 镜像槽位同时未定而多次进入失败列表时，文案中 MUST 只出现一次该专名。不同专名 MUST 仍全部保留。零命中仍 SHALL 反馈无法识别，MUST NOT 因此改为常识猜字典事件或 `is_new_event`。

#### Scenario: Top and events mirror same name shows once

- **WHEN** 分类结果顶层与 `events[0]` 均为 `event_name=AD` 且无 `event_id`，且备注反查对该专名零命中
- **THEN** 用户可见 content SHALL 为（或等价）「无法识别对应的事件「AD」。」
- **AND** MUST NOT 出现「AD、AD」
- **AND** `missing_events` SHALL 在去重后仅含一个 `AD`（保序）

#### Scenario: Distinct unresolved names still listed

- **WHEN** 同一句存在两个不同未定专名（如 AD 与 DHA）且均备注零命中
- **THEN** 无法识别文案 SHALL 同时包含这两个专名（去重后仍为两项）
---

### Requirement: History timestamps are human-readable before LLM

系统在将喂养历史注入 LLM 提示之前，SHALL 把 `startTime`/`endTime` 从 Unix 时间戳转换为 Asia/Shanghai 时区的中文可读时间；SHALL 自动区分秒与毫秒时间戳。

#### Scenario: Point-query relative format within one hour

- **WHEN** 记录时间距现在不足 1 小时且采用点查/相对样式
- **THEN** 注入文本 SHALL 使用「刚刚」或「N分钟前」形式，而非原始时间戳数字

#### Scenario: Point-query minimal calendar beyond one day

- **WHEN** 记录时间距现在超过 1 天且与当前同属一年
- **THEN** 可读时间 SHALL 包含月日与时分，且不必包含年份

#### Scenario: Cross-year includes year

- **WHEN** 记录年份与当前年份不同
- **THEN** 可读时间 SHALL 包含年份

### Requirement: Latest history window is used for prompts

向 LLM 注入历史时，系统 SHALL 使用按时间从新到旧排列后的最近 N 条（或等价「最新窗口」），SHALL NOT 在倒序列表上误取最旧的尾部片段作为「最近记录」。

#### Scenario: Newest events preferred

- **WHEN** 历史列表含超过 N 条且已按时间倒序
- **THEN** 注入的窗口 SHALL 包含最新的记录而非最旧的 N 条

### Requirement: Summary questions use history over a time window

对「最近 N 天 / 总结 / 变化」类喂养汇总问题，系统 SHALL 将其视为查记录路径（非 feeding 直接落库），拉取对应时间窗与相关事件记录，并要求生成回答基于这些记录描述变化（如次数或总量趋势）；信息不足时 SHALL 明确说明。

#### Scenario: Seven-day milk summary is not feeding

- **WHEN** 用户输入类似「总结最近7天孩子的吃奶变化」
- **THEN** 向量/门禁路径 SHALL NOT 将其作为直接 feeding 落库；后续 SHALL 走查记录/clinic 答题路径

#### Scenario: Summary answer cites record-based trend

- **WHEN** 最近 7 天存在吃奶相关记录且用户要求总结变化
- **THEN** 回答 SHALL 体现基于记录的次数或量级信息（或明确数据不足），禁止完全脱离记录的空泛总结

### Requirement: Point-query answers must state readable start time

对询问「上次/什么时候开始」类问题，clinic 生成提示 SHALL 要求模型直接使用注入的可读开始时间作答，SHALL NOT 仅使用模糊时间表述。

#### Scenario: Last sleep start uses formatted time

- **WHEN** 用户问上一次睡眠何时开始且历史中有带 startTime 的睡眠记录
- **THEN** 回答 SHALL 包含与注入可读时间一致的具体时间信息
---
---

### Requirement: 点查必须先定事件且每条带备注

当用户问「上次/什么时候/何时」等点查时，系统 SHALL 在拉史前确定 `event_ids`（分类、缓存或备注探针确认后的字典叶子）。系统 MUST NOT 在点查路径用空 `event_ids` 拉取全类型原始行并注入 prompt 或生成模型。点查返回的每条记录 MUST 包含时间、用量或时长（若有）以及备注（空则省略）。播报 SHALL 使用模板，MUST NOT 再调用历史答题 LLM。

#### Scenario: 已知事件点查
- **WHEN** 用户问「上一次拉屎是什么时候」且分类给出该事件 `event_id` 与 Unix 时间窗
- **THEN** 系统 SHALL 仅按该 `event_id` 调用 filter
- **AND** `content` SHALL 用模板给出最近一条的时间（有备注则带上）
- **AND** SHALL NOT 调用 `judge_data_requirement` 或历史生成 LLM

#### Scenario: 点查禁止全事件原始行
- **WHEN** 点查意图的 `event_ids` 为空且备注探针亦未定出唯一或待确认事件
- **THEN** 系统 SHALL 确认或说明无法确定事件
- **AND** MUST NOT 把该设备窗口内全部原始 history 行注入 prompt

### Requirement: 日汇总必须先压缩

当用户问整天、趋势或无法在分类阶段定事件时，系统 MAY 按时间窗拉取多类型记录，但 MUST 立即压缩为按日 `{事件名}+{备注}：用量/时长/次数`，MUST NOT 把原始 list 交给生成模型或塞进意图分类 prompt。

#### Scenario: 整天问法只注入压缩摘要
- **WHEN** 用户问「今天吃了什么」且走日汇总
- **THEN** 注入或播报的数据 SHALL 为压缩摘要
- **AND** SHALL NOT 为原始 history JSON 数组

### Requirement: 时间窗使用 Unix 秒

查记录的 `startTime`/`endTime` SHALL 为 Unix 秒。分类提示词 SHALL 注入当前上海时区墙钟与 unix。Python 拉史 SHALL 校验并夹紧窗口，MUST NOT 再把 `today|yesterday|last_7_days` 等枚举自行换算为起止时间。clinic、tip、care-alert 调用共享拉史时 SHALL 传入已计算的 unix，MUST NOT 再传上述枚举。

#### Scenario: 分类给出 unix 窗
- **WHEN** 用户问「昨天喝了多少奶」
- **THEN** 拉史请求的 startTime/endTime SHALL 为昨天上海时区对应的 Unix 秒
- **AND** SHALL NOT 依赖 `time_range=yesterday` 映射函数

### Requirement: 多事件点查分别说明

当点查包含多个 `event_ids` 时，系统 SHALL 按事件分别模板播报最近一条或明确「没有记到 X」。

#### Scenario: 两事件分别回答
- **WHEN** 用户问「上一次睡觉拉屎分别在什么时候」且两事件均有记录
- **THEN** `content` SHALL 分别给出两事件最近时间
- **AND** 若其中一件无记录 SHALL 明确说没有记到该事件

### Requirement: 查记录确认话术必须点出事件名

当查记录需要用户确认时，`confirm_message` SHALL 由 Python 根据字典解析出的事件名生成，MUST 包含该名称（叶子或父）。系统 MUST NOT 使用「该事件」等不含具体名称的兜底。有 `event_id` 但名为空时 MUST 回查事件字典补名。

#### Scenario: Leaf history confirm names the event
- **WHEN** 用户问「上一次尿尿是什么时候」且分类给出尿尿
- **AND** 需要确认
- **THEN** `confirm_message` SHALL 含「尿尿」
- **AND** SHALL NOT 仅为「请确认是否查询该事件的历史？」

#### Scenario: Parent history confirm names the parent
- **WHEN** 用户问「上一次换尿布是什么时候」且分类给出父事件换尿布
- **AND** 需要确认
- **THEN** `confirm_message` SHALL 含「换尿布」

### Requirement: 查父展开子孙叶子并播报最近一条

当点查的已定事件为父事件时，系统 SHALL 递归收集其全部子孙叶子（不只直接子节点），按这些叶子 id 一次 filter 拉史，取 `startTime` 离现在最近的一条作为结果。`content` SHALL 同时点出父名与该叶子名。若无记录 SHALL 说明没有记到该父相关记录。本条 MUST NOT 改变用户显式点名多件叶子的「分别」播报。

#### Scenario: Last diaper is the latest among pee and poop
- **WHEN** 用户确认查询「换尿布」
- **AND** 叶子为尿尿与拉屎
- **AND** 最近一条是今天 14:11 的尿尿（一次性）
- **THEN** `content` SHALL 表明上一次换尿布的时候是尿尿，并使用相对时间（如今天 14:11）
- **AND** SHALL NOT 分别列出尿尿与拉屎各一条

#### Scenario: Nested parent expands to true leaves
- **WHEN** 父事件下仍有父节点
- **THEN** 拉史所用 `event_ids` SHALL 为递归得到的叶子 id
- **AND** SHALL NOT 只用直接子节点（若直接子仍为父）

#### Scenario: Explicit multi-leaf still reported separately
- **WHEN** 用户问「上一次睡觉拉屎分别在什么时候」且分类给出两个叶子 id
- **THEN** `content` SHALL 分别给出两事件最近时间
- **AND** SHALL NOT 塌成只报最近的一件

### Requirement: 点查模板按一次性计时计数区分

点查（非日汇总）播报 SHALL 按事件字典 `event_type`（`one|time|number`）使用模板，时间口吻保持相对时间（刚刚 / N分钟前 / 今天 HH:mm 等）。一次性 MUST NOT 带 number。计时已结束 MUST 带用时（时分）。计时无有效 `endTime` MUST 说明开始相对时间且现在正在进行中。计数 MUST 说「数量为：」后接数值；空或缺失 SHALL 视为 0。日汇总路径 MUST NOT 因本条改写。

#### Scenario: One-shot leaf has no quantity
- **WHEN** 点查一次性叶子且有记录
- **THEN** `content` SHALL 含事件名与相对时间
- **AND** SHALL NOT 包含数量为或 eventNumber

#### Scenario: Timer in progress
- **WHEN** 点查计时叶子且记录无有效结束时间
- **THEN** `content` SHALL 说明该相对时间开始的，现在正在进行中

#### Scenario: Count zero still spoken
- **WHEN** 点查计数叶子且 eventNumber 为空或 0
- **THEN** `content` SHALL 包含「数量为：0」

### Requirement: 点查上次优先已完成记录

对「上一次/上次/最近一次」类点查（`op=read` 且忽略或等价点查窗），系统在候选历史中选答时 SHALL **服从查史播报策略维** `point_pick`（来自独立飞轮或查史播报小 LLM，见 `intent-history-speak-flywheel`）。当且仅当 `point_pick=prefer_completed` 时，系统 SHALL 跳过无有效 `endTime` 的进行中记录、优先采用上一笔已完成记录作答。当 `point_pick=latest` 时，系统 SHALL 按开始时间取最近一条（进行中可胜出），MUST NOT 在存在更新的进行中行时仍强制答更早已完成。缺维时 MUST NOT 静默等同本要求的旧「无条件优先已完成」行为。

#### Scenario: prefer_completed 时进行中之上答上一笔完成
- **WHEN** `point_pick=prefer_completed` 且用户点查某计时事件
- **AND** 最新一行为进行中，且更早存在已完成记录
- **THEN** `content` SHALL 基于该已完成记录作答
- **AND** SHALL NOT 把进行中行的开始时间说成上一次发生时间

#### Scenario: latest 时答最近进行中
- **WHEN** `point_pick=latest` 且最新一行为进行中、更早有已完成
- **THEN** `content` SHALL 基于该进行中行作答（话术再服从 `open_speak`）

#### Scenario: prefer_completed 且仅有进行中一条
- **WHEN** `point_pick=prefer_completed` 且该事件筛选结果仅有一条进行中、无已完成
- **THEN** `content` SHALL 按 `open_speak` 播报进行中（`in_progress` 时可为「目前仅找到一条记录…正在进行中」形式；`elapsed` 时为已持续时长）

### Requirement: 父事件点查同样跳过进行中

父事件点查展开子孙叶子后，取「最近」时 SHALL 同样服从 `point_pick`：`prefer_completed` 时跳过进行中行并在已完成中取最近；`latest` 时按开始时间取最近（进行中可胜出）。若选中为进行中，SHALL 按 `open_speak` 播报，并可点出父名与叶子名。

#### Scenario: 父事件下 prefer_completed 且最新为进行中
- **WHEN** `point_pick=prefer_completed` 且用户点查父事件，子孙中最新为进行中、另有已完成
- **THEN** `content` SHALL 基于已完成记录作答并点出父名与对应叶子名

#### Scenario: 父事件下 latest 且最新为进行中
- **WHEN** `point_pick=latest` 且子孙中开始时间最近为进行中
- **THEN** `content` SHALL 基于该进行中行作答（服从 `open_speak`）

### Requirement: history_mode=daily 由分类驱动区段事实播报

当意图结果 `history_mode` 为 `daily` 且存在 `op=read` 时，`speak_history`（或等价）SHALL 按已有日汇总路径播报：使用共享喂养史紧凑聚合（含时刻流水与总量/次数等总量段，以及窗内相邻日事实增减摘要若有），MUST NOT 回落到「上一次」点查模板。当 `history_mode` 为 `point` 或缺省时，SHALL 保持既有点查/父塌缩模板行为。分类未给出 `history_mode` 但用户语义明显为区间次数/合计时，实现 MAY 在进入播报前纠偏为 `daily`（若采用，须有中文注释说明）。

#### Scenario: 今天几次播日报而非上一次
- **WHEN** 分类产出 history + read + `history_mode=daily` + 今日时间窗
- **AND** 拉史返回该窗内多条喂养记录
- **THEN** 用户可见 content SHALL 为日汇总/紧凑事实播报（可含次数或总量信息）
- **AND** MUST NOT 仅用单条「上一次…」点查句冒充全日次数

#### Scenario: point 模式不受 daily 改写
- **WHEN** `history_mode` 为 `point` 或未设且走点查
- **THEN** 系统 SHALL 继续使用既有点查模板
- **AND** MUST NOT 强制改为 daily 紧凑全文

### Requirement: 区段 daily 拉史 limit 须足够覆盖常见窗

当 `history_mode=daily` 且用户未指定更小 limit 时，系统 SHALL 使用不低于实现约定下限的拉取条数（建议默认至少 50），以降低「本周/近几日」被默认 20 条截断导致次数/合计不全的风险。`point` 模式可继续使用既有默认 limit。

#### Scenario: daily 默认提高 limit
- **WHEN** 播报路径为 daily 且 intent.limit 为空
- **THEN** 拉史请求的 limit SHALL 不低于约定的 daily 默认下限（≥50 或设计文档写明的值）

### Requirement: 查史确认后须保留 history_mode 进入播报

当用户对查史意图完成确认（含叶子软确认是/否、父消歧选叶、或查父确认）后，系统在调用 `speak_history`（或等价）之前 MUST 将分类阶段得到的顶层 `history_mode`（`point`|`daily`）写回执行用意图字段；若分类曾给出 `limit`，MUST 一并保留。MUST NOT 因确认中间态丢失字段而将本应为 `daily` 的查询回落为默认 `point` 点查模板。

#### Scenario: 今天几次确认后仍走 daily
- **WHEN** 分类结果为 history + read + `history_mode=daily`（如「今天喝了几次水」）
- **AND** 用户经查史软确认通过后进入播报
- **THEN** 执行用意图的 `history_mode` SHALL 为 `daily`
- **AND** 播报 SHALL 使用日汇总/紧凑聚合路径
- **AND** MUST NOT 仅用「上一次…数量为…」点查话术回答次数问

#### Scenario: 点查确认后仍为 point
- **WHEN** 分类结果 `history_mode=point` 且用户确认通过
- **THEN** 播报路径 SHALL 保持 point（或既有父塌缩点查）行为

### Requirement: 缓存串台不得用错误 history_mode 播报查史

系统 MUST NOT 在意图缓存误命中（原文为区间次数/汇总而载荷为点查，或原文为上一次/什么时候而载荷为 daily）时，用错误模板向用户播报查史结果。此类冲突 MUST 在播报前被拒命中并回落分类，使得「今天喝水几次」类问法不会仅因向量近邻「上一次喝水…」而走点查或错误 mode。

#### Scenario: 几次问法不因近邻上一次而点查播报
- **WHEN** 用户问「今天喝水几次」
- **AND** 缓存近邻为上一次点查类喝水条目
- **THEN** 系统 MUST NOT 仅用该点查载荷完成播报
- **AND** SHALL 经分类（或门闩拒命中后的等价路径）再决定 `history_mode`

### Requirement: daily 缺窗时须按日词规则补时间窗

当 `history_mode` 为 `daily`、存在 `op=read`、且相关 read 的有效拉史起止均缺失（0/空）、且 `ignore_time_range` 不为真时，系统在拉史之前 MUST 根据用户原文中的日历日词（至少支持今天/昨日/前天，本周按实现约定）补全 Asia/Shanghai 下的 unix 时间窗并用于 filter。MUST NOT 在用户明确「昨天/今天」等而窗仍缺失时无时间界拉取后冒充该日次数或清单。

#### Scenario: 昨天几次补昨天整日窗
- **WHEN** 用户问「昨天喝了几次水」（或语义等价）
- **AND** 分类为 history + daily + read，但 start/end 无效
- **AND** 用户确认后进入播报拉史
- **THEN** 拉史请求 SHALL 带有对应「昨天」日历日的 startTime/endTime（或等价）
- **AND** MUST NOT 仅用无时间参数的 filter 拉近期多日

#### Scenario: 已有有效窗不覆盖
- **WHEN** daily read 已带非零有效时间窗
- **THEN** 系统 MUST NOT 用日词规则覆盖该窗

### Requirement: 次数问 daily 须显式报次数

当用户原文为次数问（含几次/多少次等实现约定线索）且走 `history_mode=daily` 播报时，用户可见 content MUST 显式包含该查询事件在窗内的发生次数。对 `event_type=number` 的叶子，MUST NOT 仅以「总量{毫升}」回答次数问而不给出次数。

#### Scenario: 昨天喝水几次听到次数
- **WHEN** 用户问「昨天喝了几次水」且 daily 拉史窗内该事件有 1 条记录
- **THEN** content SHALL 体现 1 次（或等价「昨天喝水 1 次」）
- **AND** MUST NOT 仅输出多日【本地摘要】与「总量 xml」而无次数

### Requirement: 查史点查收归 read·record

点查/日汇总类查史 MUST 在顶层意图轨为 `read` 且 R 内 `source=record` 时执行。选行与进行中话术 SHALL 服从整段查史播报飞轮（或等价 R·record 播报层），MUST NOT 依赖已废除的顶层 `history` target_type 作为唯一入口。

#### Scenario: 睡了多久了走 read record
- **WHEN** 用户说「睡了多久了」且判为 read + source=record
- **THEN** 系统 SHALL 走查史拉数与 record 播报策略
- **AND** MUST NOT 要求顶层 target_type=history
---

### Requirement: Python 经 HTTP 执行历史增删改

在意图已确认且不需要继续澄清时，Python 服务 SHALL 通过兄弟仓 history-service **一条**批量 HTTP（`POST /device/history/api/event/batch`）执行喂养记录的增、改、删或结束进行中的记录。系统 MUST NOT 把落库决策留给 Go 语音层根据原文或 `action` 再次判断。既有单条 add/update/delete/end-latest 可保留给 App，意图路径 MUST 走 batch。Python MUST NOT 直连数据库。系统 MUST NOT 因字典外名称创建新事件类型。

#### Scenario: 单次记录走 add
- **WHEN** 意图为 `op=create` 且事件动作为 `one`，叶子 `event_id` 已确定
- **THEN** 系统 SHALL POST add，写入 deviceNo、eventId、数量与时间
- **AND** 成功后 `content` SHALL 为已记录类自然语言（非空）

#### Scenario: 结束进行中走 end-latest
- **WHEN** 意图为 `op=create` 且事件动作为 `end`
- **THEN** 系统 SHALL 调用 end-latest（或先 latest 再 update 结束时间）
- **AND** SHALL NOT 再新增一条仅含结束语义但未关联进行中记录的重复行（除非兄弟仓接口语义如此）

#### Scenario: 删除走 delete
- **WHEN** 意图为 `op=delete` 且已解析到历史行 id
- **THEN** 系统 SHALL POST delete，body 含 id 与 deviceNo
- **AND** 成功后 `content` SHALL 说明已删除

### Requirement: 多事件逐条执行且使用子项字段

当 `events` 长度大于 1 时，系统 SHALL 将全部子项放入同一次 batch 的 `items[]`，每项使用该子项的 `event_id`、`action`、`quantity`。系统 MUST NOT 用整句重新做事件名匹配，MUST NOT 把所有子项数量写死为 1。batch 部分成功时 MUST 做成的做；`content` MUST 同时说明成功项与未成功项及原因（不得假装全部成功）。

#### Scenario: 两件 create 使用各自 event_id
- **WHEN** `events` 为喝奶 `one` 120 与换尿布 `one`
- **THEN** 系统 SHALL 一次 batch 提交两条 create
- **AND** 第一条数量 MUST 为 120，第二条 MUST NOT 被写成 120 除非子项自带该数量

### Requirement: 查记录在意图图内完成

当 `op=read` 或 `target_type=history` 时，系统 SHALL 在意图图内按已定事件（及可选备注）拉取历史并用模板填写 `content`，SHALL NOT 调用 `call_clinic_agent`、`clinic_graph` 或历史答题 LLM。

#### Scenario: 上次某事件时间
- **WHEN** 用户问「上一次拉屎是什么时候」且历史中有该事件
- **THEN** `content` SHALL 基于拉取的历史给出时间点
- **AND** 执行路径 SHALL NOT 进入 clinic 模块图

### Requirement: 未确认不得写库

当 `need_confirm` 为 true 时，系统 MUST NOT 调用 add/update/delete/end-latest，MUST NOT 写入意图缓存。

#### Scenario: 软确认不落库
- **WHEN** 分类或缓存结果需要用户确认
- **THEN** 响应 SHALL 带 `need_confirm` 与 `confirm_message`
- **AND** history-service 写接口在本轮 MUST NOT 被调用

### Requirement: 落库回执必须说明成败

批量执行完成后，`content` SHALL 使用模板说明结果：全部成功时逐项说明已记录/已改/已删；部分成功时同一段同时列出成功项与未成功项及原因；全部失败时只说明原因。系统 MUST NOT 在落库成功后返回空 `content` 或仅依赖 Go 再编话术。系统 MUST NOT 用生成 LLM 编写该回执。

#### Scenario: 部分入库同时说明
- **WHEN** batch 中喝奶 create 成功、换尿布因缺少字典叶子失败
- **THEN** `content` SHALL 同时包含已记录喝奶与换尿布未入库的原因
- **AND** SHALL NOT 只说「好的，已记录」而不提失败项

### Requirement: 禁止创建新事件类型

当用户词不在事件字典中时，系统 MUST NOT 设置 `is_new_event` 并调用设备侧按名称建档。记事件场景 SHALL 将该名称列入 `missing_events` 并在 `content` 或确认话术中说明未操作原因。查记录场景 SHALL 按备注候选处理（见 `history-remark-filter`）。

#### Scenario: 未知名称不建档
- **WHEN** 用户说「记一笔 AD」且字典无 AD
- **THEN** 系统 SHALL NOT 创建名为 AD 的事件类型
- **AND** SHALL 确认或说明 AD 不是单独事件（例如是否记录营养品并写备注 AD）

### Requirement: 分类默认先确认再落库

当意图来自分类 LLM（缓存未命中）时，系统 SHALL 设置 `need_confirm` 且本轮不写库。免确认仅适用于意图缓存高置信命中。多事件 MUST 软确认。父节点 MUST 只消歧、不落库。

#### Scenario: LLM 分类后不直接写库
- **WHEN** 缓存未命中且分类 LLM 返回单次 create 喝奶
- **THEN** 响应 SHALL `need_confirm=true`
- **AND** 本轮 MUST NOT 调用 batch

### Requirement: 结束计时只交事件 id 与 action=end

当子项 `action=end` 且目标为字典叶子时，Python 组装 batch 项 SHALL 使用该叶子 `eventId` 与 `op=end`（或等价 `action=end`）。该项的历史行 id MUST 为 0 或不传。系统 MUST NOT 为结束计时先调用 filter/latest 查询进行中记录，MUST NOT 由 Python 填写结束时间。结束最近一条的语义由兄弟仓按 `eventId` 完成。

#### Scenario: 停止爬练习不查进行中
- **WHEN** 已确认意图含爬练习 `action=end` 且字典有该叶子 id
- **THEN** batch 中对应项 SHALL 带该 `eventId` 且 `op` 为 end
- **AND** SHALL NOT 携带非 0 的历史行 id
- **AND** 本请求 MUST NOT 为该 end 项额外调用 latest 或 filter

### Requirement: 落库前按字典事件类型覆盖起止时间

组装 batch 之前，系统 SHALL 按事件字典该叶子的 `event_type` 覆盖子项时间，MUST NOT 使用 LLM 返回的 `event_type`。字典类型不是 `time`（含 `one`、`number` 以及缺省）时，create 项 MUST 设置 `endTime` 等于 `startTime`，MUST NOT 使用 `endTime=0`。字典类型为 `time` 且子项 `action=end` 时走结束项（见上条）。字典类型为 `time` 且子项不是 `end` 时，create 项 MAY 使用 `endTime=0` 表示进行中。

#### Scenario: 一次性不得记成进行中计时
- **WHEN** 叶子字典 `event_type` 为 `one` 或 `number`，且意图为 create
- **THEN** 提交 Go 的该项 `endTime` SHALL 等于该项 `startTime`
- **AND** SHALL NOT 为 0

#### Scenario: 计时开始允许进行中
- **WHEN** 叶子字典 `event_type` 为 `time` 且子项 `action` 为 `start`（或非 end 的记录）
- **THEN** 提交 Go 的该项 SHALL 为 create 且 `endTime` 可为 0

#### Scenario: 缺类型按非计时处理
- **WHEN** 叶子字典缺少 `event_type` 或类型无法识别
- **THEN** create 项 `endTime` SHALL 等于 `startTime`

### Requirement: 同一 batch 中结束项先于新建项

当一次 batch 同时含 `op=end` 与 `op=create` 的子项时，系统 SHALL 在提交前将全部 end 项排在全部 create 项之前。系统 MUST NOT 依赖模型 `events[]` 的原始顺序。

#### Scenario: 停爬并开始坐时先 end
- **WHEN** 已确认 `events[]` 为爬练习 end 与坐练习 start
- **THEN** 提交 Go 的 `items[]` SHALL 先出现爬练习 end，再出现坐练习 create

### Requirement: 计时 create 尊重显式结束时间

将意图转为 Go batch 子项时，对字典 `event_type=time` 的 create：若子项 `end_time`（或等价字段）大于 0，系统 SHALL 将该值作为 `endTime` 提交，MUST NOT 强制改为 0。仅当未提供有效结束时间时，计时 create 的 endTime SHALL 为 0（开表）。瞬时非计时 create 的 endTime 仍与 startTime 对齐的既有行为 MUST NOT 因本条破坏。

#### Scenario: 显式 end 不被抹掉
- **WHEN** 意图 events 含计时 create 且 end_time 为某正 Unix 秒、start_time 更早
- **THEN** batch item 的 endTime SHALL 等于该 end_time
- **AND** MUST NOT 为 0

#### Scenario: 无 end 仍开表
- **WHEN** 计时 create 无有效 end_time
- **THEN** batch item 的 endTime SHALL 为 0
---

### Requirement: Shared compact history builder lives in app/shared

系统 SHALL 在 `app/shared` 提供唯一的喂养史紧凑聚合构建函数，将原始 `history_events` 转为按上海日历日 × 事件名聚合的文本行，并可选产出 `eventName=eventId` 对照表（legend）。行内 MUST NOT 嵌入 eventId。聚合规则本变更 MUST 与迁入前 care_alert compact 行为一致（日历日标签、时刻列表、按类型总量/时长/次数分段）。

#### Scenario: Build returns text and legend

- **WHEN** 调用方传入含可解析时间与事件名的 history_events
- **THEN** 函数返回非空的 history 文本块（多行聚合）以及可用的 name→id legend（当事件带 id 时）
- **AND** history 文本行中 MUST NOT 出现 eventId

#### Scenario: Empty input

- **WHEN** history_events 为空或无法解析出任何日历日
- **THEN** history 文本 SHALL 表示为无数据占位（如「（无）」）
- **AND** legend MAY 为空串

### Requirement: Care-alert consumes shared compact with legend

护理留意分析提示词 SHALL 使用共享构建函数注入近期喂养聚合文本，并 SHALL 注入 legend 供模型回填 `eventId`。软兜底与规范化路径 MUST 继续依赖合法 eventId（无 legend 时允许空 items，行为与迁入前一致）。拉取时间窗与 limit MUST 仍由 care_alert 自身 DataRequirement 决定（本变更不改为统一窗长）。

#### Scenario: Analyze user message includes history and legend

- **WHEN** care_alert 组装 analyze 用户消息且存在可用历史
- **THEN** 消息包含共享聚合史块
- **AND** 包含独立的事件名与 id 对照说明（仅回填用）

### Requirement: Growth-trajectory generate uses shared compact text

成长轨迹最终生成用户消息 SHALL 使用共享聚合的 `history_text` 作为近期喂养背景，SHALL NOT 再注入原始 history 事件 JSON 预览作为主史块。`prior_feedback`、问答与画像注入 MUST NOT 因本需求改变。legend MUST NOT 作为成长轨迹必选注入。拉取窗长 MUST 仍由成长轨迹自身 DataRequirement 决定。

#### Scenario: Generate prompt uses compact not raw JSON list

- **WHEN** growth_trajectory 进入 generate 且 state 含 history_events
- **THEN** 用户消息喂养段为共享聚合文本（可空则弱化喂养段）
- **AND** MUST NOT 以未聚合的事件对象 JSON 数组作为该段主内容

### Requirement: Clinic needs-history path uses shared compact text

当 clinic 以需要喂养史模式生成回答时，注入 LLM 的喂养史主块 SHALL 为共享紧凑聚合文本。系统 MUST NOT 再调用 `build_daily_history_summary`。clinic 的历史拉取范围仍由既有 needs_history / data_requirement 逻辑决定。

#### Scenario: Clinic with history injects compact block

- **WHEN** clinic 构建回答用户消息且 needs_history 为真且存在 history_events
- **THEN** 用户消息包含共享聚合史块
- **AND** MUST NOT 包含由 `build_daily_history_summary` 生成的薄按日汇总段

### Requirement: Intent daily mode uses shared compact text without legend

当意图查记录走 `history_mode=daily` 模板播报时，播报 content SHALL 使用共享聚合的 `history_text`（无数据时给出无记录类说明）。播报 MUST NOT 向用户输出 legend（name=id）对照表。`history_mode=point`（及父事件塌缩点查）路径 MUST NOT 因本需求改写。

#### Scenario: Daily mode speaks compact lines

- **WHEN** speak_history 处理 read 且 history_mode 为 daily 且拉史返回若干行
- **THEN** content 基于共享聚合文本
- **AND** content MUST NOT 含「事件名=数字id」对照表行

#### Scenario: Point mode unchanged

- **WHEN** speak_history 处理 read 且 history_mode 为 point（或缺省 point）
- **THEN** 仍使用既有点查模板播报
- **AND** MUST NOT 强制改为紧凑聚合行

### Requirement: Thin daily summary helper is removed

系统 MUST NOT 再提供或调用 `build_daily_history_summary`。原依赖方 MUST 已改用共享紧凑聚合。

#### Scenario: No remaining callers

- **WHEN** 本变更落地后检查代码库
- **THEN** 不存在 `build_daily_history_summary` 定义与引用

### Requirement: Compact clock tokens MAY include remark

共享紧凑流水中，每条记录的时刻片段 SHALL 在存在非空备注时附加括号备注（例如 `08:10(AD)`）。空或仅空白备注 MUST NOT 输出括号。进行中标记 `~` 与备注并存时，`~` SHALL 紧跟时刻、位于备注括号之前（例如 `20:56~(夜醒)`）。史行仍 MUST NOT 嵌入 eventId。

#### Scenario: Remark bound to clock

- **WHEN** 某条喝奶记录 start 为当日 08:10 且 remark 为「AD」
- **THEN** 对应流水行的时刻列表中包含 `08:10(AD)`（或等价截断后的备注）

#### Scenario: Empty remark omitted

- **WHEN** 记录 remark 为空或仅空白
- **THEN** 时刻片段 SHALL 不含 `()` 备注括号

### Requirement: Local day-chain summary is prepended to history_text

`build_feeding_history_prompt_blocks`（或等价共享入口）返回的 `history_text` SHALL 在流水行之前包含本地确定性摘要块（建议标题如「【本地摘要】」）。摘要 MUST 对输入 `history_events` 中出现的**全部**上海日历日，按日序对每一对相邻日做对比。对比键 SHALL 为 `eventName`。摘要 MUST NOT 使用诊断或恐吓措辞。函数签名仍为 `(history_text, legend)`；legend 语义不变。

#### Scenario: Adjacent day delta in seven-day window

- **WHEN** 窗内含 03-17 与 03-18 的配方奶（number）与母乳（time）记录且较前日有非零增减
- **THEN** `history_text` 摘要中包含形如「03-18较03-17」的对比行
- **AND** 该行体现配方奶数量增减与母乳时长增减（单位见下述 number/time 规则）

#### Scenario: Zero delta omitted

- **WHEN** 某事件名在相邻两日的次数与计量差值均为 0
- **THEN** 该事件 MUST NOT 出现在该日对的对比子句中

#### Scenario: API shape unchanged

- **WHEN** 调用方调用共享构建函数
- **THEN** 仍收到二元组 `(history_text, legend)`
- **AND** 摘要内容位于 `history_text` 内而非第三返回值

### Requirement: Number delta units follow event unit with ml fallback

对 number 类型事件，流水总量与摘要增减所使用的单位 SHALL 取自事件字段 `eventUnit` / `unit`（组内首个非空）；当该日或该组全部记录均无单位时，SHALL 使用 `ml` 作为兜底单位。MUST NOT 在存在非空 unit 时强行改写为 ml。

#### Scenario: Unit from field

- **WHEN** 计数事件带 `eventUnit=ml` 或其它非空 unit
- **THEN** 摘要增减与流水总量使用该 unit

#### Scenario: Missing unit falls back to ml

- **WHEN** number 事件组内无任何非空 unit
- **THEN** 文案单位 SHALL 为 `ml`

### Requirement: 次数问语境下 number 聚合须暴露次数

当调用方以次数问语境使用共享喂养史紧凑聚合（或 speak 层基于该聚合拼句）时，对 `number` 类型事件组，系统 SHALL 能提供或拼出发生次数（组内记录条数），MUST NOT 仅有毫升总量段作为次数问的唯一答案来源。非次数问语境 MAY 继续以总量段为主。

#### Scenario: number 组可得到条数
- **WHEN** 某日历日×事件名下有 2 条 number 类型喝水记录
- **AND** 上层以次数问语义消费聚合结果
- **THEN** 次数信息 SHALL 为 2（或文案含「2次」）
- **AND** 毫升总量 MAY 同时存在但不替代次数
---

### Requirement: 紧凑历史用口语日期

共享紧凑历史的日历日标签 MUST 使用中文月日。与锚点同一年时 MUST 写成「10月15日」这种不补零的「M月D日」。跨年时 MUST 写成「2025年10月15日」这种「YYYY年M月D日」。系统 MUST NOT 再输出 `10-15` 或 `2025-10-15` 作为日标签。钟点写法保持不变。

#### Scenario: 同一年的日期

- **WHEN** 记录日与锚点在同一年，且该日为 10 月 15 日
- **THEN** 紧凑历史中的该日标签 MUST 为「10月15日」
- **AND** MUST NOT 为 `10-15`

#### Scenario: 跨年的日期

- **WHEN** 记录日与锚点不在同一年，且该日为 2025 年 10 月 15 日
- **THEN** 该日标签 MUST 为「2025年10月15日」

### Requirement: 兜底汇总沿用口语日期

日汇总兜底与预测兜底的系统提示词 MUST 要求日期写成几月几号，并 MUST 禁止连字符日期。模型概括多日时 MUST 使用注入文本中的「M月D日」或带年的写法。

#### Scenario: 兜底回答不出现连字符日期

- **WHEN** 日汇总兜底或预测兜底根据紧凑历史提到 10 月 15 日
- **THEN** 给家长的正文 MUST 使用「10月15日」
- **AND** MUST NOT 使用 `10-15`
---
