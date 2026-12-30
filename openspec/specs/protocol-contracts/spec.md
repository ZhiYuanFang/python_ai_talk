# protocol-contracts

## Purpose

HTTP/Go 解包、请求别名、字段契约与对外协议对齐的行为规格。 Guards wire formats between python_ai_talk and sibling services.

<!-- migrated-from: event-id-string-contract, feedback-api-alignment, go-http-response-unwrap, http-api-alignment, python-request-snake-accept, request-alias-annotated, request-device-no-annotated-alias, request-device-no-inline-alias, shared-protocol-constants -->

## Requirements

### Requirement: Event dictionary normalizes IDs as strings

The system SHALL normalize event identity fields to strings when loading the event dictionary from the history service. Specifically, `event_id` and `parent_id` SHALL be strings (empty string when the source value is missing or null). Downstream consumers MUST NOT need to coerce these fields for equality or set membership.

#### Scenario: Numeric id from Go becomes string event_id

- **WHEN** history-service returns an option with `"id": 52` and `"parentId": 10`
- **THEN** the normalized dictionary entry SHALL contain `event_id` equal to `"52"` and `parent_id` equal to `"10"` (both of type string)

#### Scenario: Missing id becomes empty string

- **WHEN** an option lacks `id` or `id` is null
- **THEN** the normalized entry SHALL use `event_id` equal to `""` (string) and MUST NOT use the literal `"None"`

### Requirement: Tip request event_id is string

The tip stream request model SHALL declare `event_id` as a string, aligned with the Go tip client contract.

#### Scenario: Tip request accepts string event_id

- **WHEN** a client POSTs tip stream body with `"event_id": "52"`
- **THEN** validation SHALL succeed and graph state / prompts SHALL observe a string `event_id`

#### Scenario: Tip schema rejects non-coercible event_id types when applicable

- **WHEN** a client sends an `event_id` that cannot be represented as a string identifier under the request model rules
- **THEN** the API SHALL reject the request with a validation error

### Requirement: Data requirement and history filter use string event_ids

Data-requirement judgment and filtered history fetch SHALL treat `event_ids` as a list of strings. Validity checks against the event dictionary SHALL compare in string space. Outbound query parameters to Go MAY still serialize as a comma-separated string.

#### Scenario: Judge keeps only IDs present in dictionary as strings

- **WHEN** the LLM returns `event_ids` that include both valid and invalid IDs (numbers or digit strings)
- **THEN** the node SHALL coerce candidates to strings, retain only IDs present in the dictionary, and store `event_ids` as `List[str]`

#### Scenario: Filtered history receives string event_ids

- **WHEN** `get_filtered_history_events` is called with `event_ids=["1","2"]`
- **THEN** the client SHALL send query `eventIds=1,2` without requiring integer-typed list elements in Python

### Requirement: Vector store and cache compare event_id as string

Event vector store helpers and event dictionary cache change detection SHALL resolve and compare `event_id` values as strings so that `52` and `"52"` are not treated as different events after normalization.

#### Scenario: Cache diff uses string identity

- **WHEN** the previous dictionary and the new dictionary refer to the same logical event whose IDs were normalized to strings
- **THEN** change detection SHALL NOT report that event as both removed and added solely due to int/str mismatch

#### Scenario: Vector helpers stringify resolved event_id

- **WHEN** `_resolve_event_id_name` (or equivalent) reads an event whose `event_id` or legacy `id` is a number
- **THEN** the returned event id SHALL be a string suitable for metadata and where filters
---
---

### Requirement: Feedback 接口参数格式对齐

Python 服务的两个 feedback 接口 SHALL 接收 JSON Body 格式的请求参数，与 Go 侧 `PythonAIClient.submitFeedback()` 的发送方式保持一致。

#### Scenario: Go 侧调用诊疗反馈接口
- **WHEN** Go 服务通过 `POST /v1/clinic/feedback` 发送 `Content-Type: application/json` 的请求，Body 为 `{"answer_id": "clinic_xxx", "feedback": 1}`
- **THEN** Python 服务 SHALL 正确解析 JSON Body 中的 `answer_id` 和 `feedback` 字段
- **AND** Python 服务 SHALL 正常执行反馈逻辑（频率限制检查、质量分更新）
- **AND** Python 服务 SHALL 返回 `{"code": 0, "message": "反馈成功", "data": {"answer_id": "...", "feedback": 1}}`

#### Scenario: Go 侧调用小贴士反馈接口
- **WHEN** Go 服务通过 `POST /v1/tip/feedback` 发送 `Content-Type: application/json` 的请求，Body 为 `{"answer_id": "tip_xxx", "feedback": -1}`
- **THEN** Python 服务 SHALL 正确解析 JSON Body 中的 `answer_id` 和 `feedback` 字段
- **AND** Python 服务 SHALL 正常执行反馈逻辑（频率限制检查、质量分更新）
- **AND** Python 服务 SHALL 返回 `{"code": 0, "message": "反馈成功", "data": {"answer_id": "...", "feedback": -1}}`

### Requirement: Feedback 参数校验

Feedback 接口的 `feedback` 字段 SHALL 只能为 `1`（👍）或 `-1`（👎），不合法的值 SHALL 在请求解析阶段被拒绝。

#### Scenario: feedback 值不合法
- **WHEN** 调用 feedback 接口时传入 `feedback: 2` 或其他非 1/-1 的值
- **THEN** Python 服务 SHALL 返回 422 状态码（参数校验失败）
- **AND** 不执行任何后续的反馈逻辑（频率限制、质量分更新等）

### Requirement: 共享 Pydantic 模型

`FeedbackRequest` 数据模型 SHALL 定义在 `app/shared/schemas/` 共享目录下，clinic 和 tip 两个模块 SHALL 复用同一个模型。

#### Scenario: 共享模型复用
- **WHEN** `clinic_feedback()` 和 `tip_feedback()` 接收请求参数
- **THEN** 两个函数 SHALL 使用同一个 `FeedbackRequest` Pydantic 模型
- **AND** 该模型 SHALL 可从 `app.shared.schemas.feedback` 模块导入
---
---

### Requirement: 解包 GoFrame 标准响应的 data 载荷

Python 调用兄弟仓（GoFrame）HTTP API 时，SHALL 将响应体视为 `{ "code", "message", "data": <payload> }` 形态，业务字段 MUST 从 `data` 载荷读取，不得把响应根对象误当作业务 `data`。

#### Scenario: 标准包装下读取 list
- **WHEN** 兄弟仓返回 `{ "code": 0, "message": "", "data": { "list": [ ... ] } }`
- **THEN** 客户端 SHALL 得到非空业务列表（当 `data.list` 非空时）
- **AND** SHALL NOT 因在根对象上查找 `list` 而得到空列表

#### Scenario: 事件字典接口
- **WHEN** 调用 `get_event_dictionary()` 且接口按标准包装返回含事件的 `data.list`
- **THEN** 返回的 Python 列表长度 SHALL 等于 `data.list` 中的元素数量
- **AND** 元素 SHALL 继续做既有 camelCase → snake_case 字段映射（`id`→`event_id` 等）

#### Scenario: 历史列表与筛选接口
- **WHEN** 调用 `get_history_events()` 或 `get_filtered_history_events()` 且响应为标准包装且 `data.list` 有数据
- **THEN** 返回列表 SHALL 来自 `data.list`，而非根级 `list`

#### Scenario: 宝宝画像接口
- **WHEN** 调用 `get_baby_profile(device_no)` 且 HTTP 200，响应为 `{ "code": 0, "data": { "babyName", "birthday", "sex", ... } }`
- **THEN** 返回值 SHALL 为 `data` 对象（业务字段字典），SHALL NOT 把含 `code`/`message` 的根对象整段返回给调用方

#### Scenario: data 缺失时的安全回退
- **WHEN** 响应 JSON 根对象没有 `data` 键
- **THEN** 解包逻辑 MAY 将根对象视为载荷（兼容非标准响应）
- **AND** 列表提取在找不到 `list` 时 SHALL 返回空列表而非抛出与解包无关的异常
---
---

### Requirement: Python HTTP 客户端接口路径对齐 Go 服务

Python 服务的 `HttpClient` 类 SHALL 将所有兄弟仓 API 调用路径对齐到 go_ai_talk 服务实际存在的接口路径。

#### Scenario: 调用事件字典接口
- **WHEN** Python 调用 `get_event_dictionary()`
- **THEN** 请求路径 SHALL 为 `GET /device/history/api/event/options`
- **AND** 响应解析 SHALL 从 `data["list"]` 提取事件列表
- **AND** 每个事件字段 SHALL 做 camelCase → snake_case 转换（`id`→`event_id`、`name`→`event_name`、`parentId`→`parent_id`）

#### Scenario: 调用全量历史接口
- **WHEN** Python 调用 `get_history_events(device_no, start_time, end_time, limit)`
- **THEN** 请求路径 SHALL 为 `GET /device/history/api/list`
- **AND** 参数 SHALL 以 query 方式传递（`deviceNo`、`startTime`、`endTime`、`limit`）
- **AND** 响应解析 SHALL 从 `data["list"]` 提取历史列表

#### Scenario: 调用筛选历史接口（Go filter 接口就绪时）
- **WHEN** Python 调用 `get_filtered_history_events(device_no, event_ids, start_time, end_time, limit)` 且 Go filter 接口可用
- **THEN** 请求路径 SHALL 为 `GET /device/history/api/filter`
- **AND** `event_ids` SHALL 以逗号分隔字符串作为 query 参数 `eventIds` 传递
- **AND** 响应解析 SHALL 从 `data["list"]` 提取历史列表

#### Scenario: 调用筛选历史接口（Go filter 接口未就绪时降级）
- **WHEN** Python 调用 `get_filtered_history_events()` 且 filter 接口返回 404 或错误
- **THEN** Python SHALL 自动降级为调用 `get_history_events()` 拉取全量数据
- **AND** 在本地按 `event_ids` 和时间范围过滤数据后返回

#### Scenario: 调用宝宝画像接口
- **WHEN** Python 调用 `get_baby_profile(device_no)`
- **THEN** 请求路径 SHALL 为 `GET /device/history/api/birthday`
- **AND** `device_no` SHALL 以 query 参数 `deviceNo` 传递（非 path）
- **AND** 404 时 SHALL 返回 `None`，其他错误 SHALL 抛出异常

### Requirement: Go 侧新增历史筛选接口

Go 的 history-service SHALL 提供 `GET /device/history/api/filter` 接口，支持按多事件ID和时间范围筛选历史记录。

#### Scenario: 按多事件ID和时间范围筛选
- **WHEN** 收到请求 `GET /device/history/api/filter?deviceNo=d1&eventIds=1,2,3&startTime=1000&endTime=2000&limit=50`
- **THEN** 返回该设备在时间范围内、事件ID为 1/2/3 的历史记录
- **AND** 返回结果 SHALL 按 `startTime` 倒序排列
- **AND** 返回条数 SHALL 不超过 `limit`（默认 100）

#### Scenario: 不传 eventIds 时返回所有事件类型
- **WHEN** 请求中 `eventIds` 为空或未提供
- **THEN**  SHALL 不限制事件类型，返回该设备时间范围内所有历史记录

#### Scenario: 不传时间参数时不限制时间
- **WHEN** 请求中 `startTime` 或 `endTime` 未提供
- **THEN**  SHALL 跳过对应时间条件，不限制时间范围

### Requirement: Go 侧扩展全量历史接口支持时间范围

Go 的 `GET /device/history/api/list` 接口 SHALL 扩展支持 `startTime`、`endTime`、`limit` 可选 query 参数。

#### Scenario: 传时间范围时按时间过滤
- **WHEN** 请求同时带有 `startTime` 和 `endTime`
- **THEN** 返回结果 SHALL 限制在该时间范围内

#### Scenario: 传 limit 时限制返回条数
- **WHEN** 请求带有 `limit` 参数
- **THEN** 返回条数 SHALL 不超过 `limit`（优先级高于 pageSize）

#### Scenario: 不传新参数时保持原有分页行为
- **WHEN** 请求仅带 `page` 和 `pageSize`（原有调用方式）
- **THEN** 行为 SHALL 与扩展前完全一致（向后兼容）
---

### Requirement: get_filtered_history_events 透传 ignoreTimeRange

`HttpClient.get_filtered_history_events` SHALL 增加可选参数 `ignore_time_range`（默认 false / 未传视为 false）。当该参数为真时，请求 MUST 在 query 中包含 `ignoreTimeRange=true`；为假或未传时 MUST NOT 写入该 query 键。路径仍为 `GET /device/history/api/filter`；`deviceNo`、`eventIds`、`startTime`、`endTime`、`limit`、`remark` 的既有序列化规则 MUST 保持不变。

#### Scenario: 为真时写入 query

- **WHEN** 调用 `get_filtered_history_events(..., ignore_time_range=True)`，且同时传入非空 `start_time`/`end_time`
- **THEN** 发出的 HTTP 请求 MUST 包含 query `ignoreTimeRange=true`
- **AND** MUST 仍可包含 `startTime`/`endTime`（由 Go 侧按开关忽略）

#### Scenario: 默认不传该 query

- **WHEN** 调用 `get_filtered_history_events` 且未传 `ignore_time_range` 或为 false
- **THEN** 请求 query MUST NOT 包含 `ignoreTimeRange`
- **AND** 时间与其它筛选参数行为 MUST 与本变更前一致
---

### Requirement: Intent 请求接受 snake_case device_no

`IntentRequest` SHALL 接受 JSON 字段名 `device_no`（snake_case）作为设备编号入参。若保留 camelCase 过渡别名，MUST 同时接受 `deviceNo`，且 MUST NOT 在仅发送 `device_no` 时返回 422。

#### Scenario: Go snake body 通过 Intent 校验

- **WHEN** 调用方 POST 意图分析接口，body 含 `"device_no": "<非空>"` 及合法的 `text`、`model`
- **THEN** Pydantic SHALL 成功解析为 `IntentRequest`，且 `device_no` 属性等于该值
- **AND** SHALL NOT 因缺少 `deviceNo` 而返回 422

#### Scenario: 过渡双收 camel deviceNo（若启用）

- **WHEN** 调用方 POST 意图分析接口，body 使用 `"deviceNo"` 而非 `device_no`
- **THEN** 系统 SHALL 仍能成功解析（过渡兼容）或按实现选择仅 snake；若选择仅 snake，本场景不适用但前一场景 MUST 成立

### Requirement: Clinic 请求接受 snake_case device_no

`ClinicRequest` SHALL 接受 JSON 字段名 `device_no`。MUST NOT 因只认 `deviceNo` alias 而拒绝 Go snake body。

#### Scenario: Go snake body 通过 Clinic 校验

- **WHEN** 调用方 POST 诊疗接口，body 含 `"device_no": "<非空>"` 及合法的 `question`、`model`
- **THEN** Pydantic SHALL 成功解析为 `ClinicRequest`
- **AND** SHALL NOT 因缺少 `deviceNo` 而返回 422

### Requirement: Tip 请求接受 snake_case 设备与上下文字段

`TipRequest` SHALL 接受 JSON 字段名 `device_no`、`baby_age_months`、`current_time`（均为 snake_case）。MUST NOT 因只认 `deviceNo` / `babyAgeMonths` / `currentTime` 而拒绝 Go `PythonAIClient.TipStream` 的现有序列化 body。

#### Scenario: Go TipStreamRequest snake body 通过校验

- **WHEN** 调用方 POST tip stream 接口，body 含 `device_no`、`baby_age_months`、`current_time`（及合法的 `event_id`、`event_name`、`model`）
- **THEN** Pydantic SHALL 成功解析为 `TipRequest`
- **AND** SHALL NOT 因缺少 camelCase 别名键而返回 422

### Requirement: 禁止以改 Go 客户端为 camel 作为修复手段

修复本能力时，实现 MUST 修改 Python 入站模型（或等价服务端校验），MUST NOT 将 `go_ai_talk` 的 `PythonAIClient` JSON 标签改为 camelCase 以绕过校验。

#### Scenario: 内部契约保持 snake

- **WHEN** 评审本变更的实现 diff
- **THEN** Go `PythonAIClient` 请求体字段标签 SHALL 仍为 snake_case（如 `device_no`）
- **AND** Python 侧 SHALL 已能接受上述 snake 键
---
---

### Requirement: device_no 双收且无无效 Field 警告

`IntentRequest`、`ClinicRequest`、`TipRequest`（及同文件同类字段）SHALL 以 Pydantic 认可的方式声明 `validation_alias`（例如 `Annotated[..., Field(validation_alias=AliasChoices(...))]`），使 `device_no` 与 `deviceNo` 均可入站，且应用导入/OpenAPI 生成时 SHALL NOT 对该字段发出「validation_alias has no effect」类警告（或等价无效元数据警告）。

#### Scenario: snake_case 入站成功
- **WHEN** JSON 使用 `"device_no": "..."` 且其他必填字段合法
- **THEN** 请求模型校验 SHALL 成功，属性 `device_no` 有值

#### Scenario: camelCase 入站成功
- **WHEN** JSON 使用 `"deviceNo": "..."` 且其他必填字段合法
- **THEN** 请求模型校验 SHALL 成功，属性 `device_no` 有值

#### Scenario: 导入模型不触发无效 alias 警告
- **WHEN** 导入上述请求模型并触发生成 model schema
- **THEN** 日志/stderr SHALL NOT 出现针对该 `device_no` 字段的 `UnsupportedFieldAttributeWarning`（validation_alias）
---
---

### Requirement: device_no 使用字段级 Annotated 携带 validation_alias

`IntentRequest`、`ClinicRequest`、`TipRequest` 的 `device_no` SHALL 使用字段内联形式：

`Annotated[str, Field(validation_alias=AliasChoices("device_no", "deviceNo"), ...)]`

SHALL NOT 使用模块级可复用 Annotated 类型别名；SHALL NOT 仅用 `device_no: str = Field(..., validation_alias=...)` 作为唯一声明方式（该写法在生产 schema 路径会触发无效警告）。

#### Scenario: 导入与校验无 UnsupportedFieldAttributeWarning
- **WHEN** 导入上述模型并对合法 payload 执行 `model_validate`（含生成/访问模型字段 schema 的路径）
- **THEN** SHALL NOT 出现针对 `validation_alias` / `AliasChoices(['device_no','deviceNo'])` 的 `UnsupportedFieldAttributeWarning`

#### Scenario: snake_case 入站成功
- **WHEN** JSON 使用键 `device_no` 且其他必填合法
- **THEN** 校验 SHALL 成功且 `device_no` 有值

#### Scenario: camelCase 入站成功
- **WHEN** JSON 使用键 `deviceNo` 且其他必填合法
- **THEN** 校验 SHALL 成功且映射到 `device_no`
---
---

### Requirement: device_no alias 声明在模型字段上

`IntentRequest`、`ClinicRequest`、`TipRequest` 的 `device_no` SHALL 在模型字段上直接使用 `Field(validation_alias=AliasChoices("device_no", "deviceNo"))` 或字段内联 `Annotated`（非共享类型别名），不得通过可复用 Annotated 类型别名携带 `validation_alias`。

#### Scenario: 导入/生成 schema 无无效 alias 警告
- **WHEN** 导入上述请求模型并生成 JSON schema
- **THEN** SHALL NOT 出现针对 device_no 的 `UnsupportedFieldAttributeWarning`（validation_alias has no effect）

#### Scenario: snake 与 camel 仍可入站
- **WHEN** JSON 使用 `device_no` 或 `deviceNo` 且其他必填合法
- **THEN** 模型校验 SHALL 成功
---
---

### Requirement: Shared English protocol constants

系统 SHALL 在 `app/shared/constants.py` 中以英文定义意图与澄清相关协议枚举值，且该文件 MUST NOT 包含中文 label 或展示文案。

#### Scenario: Constants module defines IntentAction

- **WHEN** 开发者查看 `app/shared/constants.py`
- **THEN** 文件中 SHALL 包含喂养/意图对外动作枚举（至少包括 `start`、`end`、`one`、`reply`、`multi` 及契约已有的其它 IntentAction 值）
- **AND** 文件中 MUST NOT 出现用于协议值的中文「开始」「结束」「记录」

#### Scenario: Code references constants instead of literals for protocol fields

- **WHEN** 业务代码设置或比较 `IntentResponse.action`、`target_type`、`match_source`、向量 `source`、或 `confirm_type` 等协议枚举
- **THEN** 实现 SHALL 使用 `app.shared.constants` 中的定义，而非散落的魔法字符串（测试夹具与 LLM prompt 模板中的示例 JSON 可除外，但出站组装路径 MUST 使用常量）

### Requirement: IntentResponse action field means intent action only

系统 SHALL 保证对外响应字段 `action` 仅表示意图动作（IntentAction），澄清会话状态 MUST 通过 `need_confirm` 与 `confirm_type` 表达，不得用 `disambiguate` 占用 `action`。

#### Scenario: Pending clarification response keeps feeding action

- **WHEN** 系统因父事件消歧或叶子确认返回 pending 澄清响应
- **THEN** `need_confirm` SHALL 为 `true`
- **AND** `confirm_type` SHALL 为 `parent_disambiguation` 或 `leaf_confirm`
- **AND** 顶层 `action` SHALL 等于该 pending 保存的喂养动作（如 `start`/`end`/`one`），MUST NOT 为 `disambiguate`

#### Scenario: Resolve operations do not become IntentResponse.action

- **WHEN** 澄清解析产生内部操作（如 confirm、select、correct、reject、ask_again、new_intent）
- **THEN** 这些值 MUST NOT 作为成功落叶子时的 `IntentResponse.action`
- **AND** 成功落到叶子时 `IntentResponse.action` SHALL 为 pending 中保存的 IntentAction

### Requirement: prediction 在线学习内部契约

Go 调用 prediction 学习或推理 MUST 携带 `deviceNo`，并 MUST 区分新增、改删/补记与只读推理。成功响应 MUST 含根级 `eventId` 与正 `nextAt`，`nextAt` MUST 为与 `startTime` 同格式、同量级的 unix 秒完整时刻。有子的根 MUST 另带胜出子 `leafEventId`，该 `nextAt` MUST 等于该子自己给出的预测时刻。`lastStart` 若出现 MUST 同为 unix 秒。infer 与 deliver 成功 MUST NOT 由 Python 写 Pro Redis。HTTP 失败时 Go MUST 视为重算失败；CUD 后失败时 Pro Redis MUST 保持空，MUST NOT 用基础轨回填。满门槛且完成当前版本重建后，若已发生非预约根仍能给出未来时刻，成功响应 MUST 含这些根的 unix 秒 `nextAt`，MUST NOT 因时刻头爆炸而对它们一律省略。CUD 成功 MUST NOT 要求 Python 先做逐条增量再返回。

#### Scenario: 新增通知走增量学习

- **WHEN** Go 通知某宝宝新建一条非预约并请求更新预测
- **THEN** 请求 MUST 能识别为新增
- **AND** 请求 MUST 含该条 `historyId`、`eventId`、用量或用时所需字段与起止时刻
- **AND** 成功响应 MUST 能解析出按根给出的 `nextAt` 列表
- **AND** 成功响应 MUST NOT 表示已启动后台重训

#### Scenario: 改删通知走重建

- **WHEN** Go 通知某宝宝修改或删除历史并请求更新预测
- **THEN** 请求 MUST 能识别为改删或补记
- **AND** MUST NOT 被当成仅新增一条的增量学习

#### Scenario: CUD 后推理失败保持空待办

- **WHEN** CUD 已清空 Pro imminent，随后 prediction 推理 HTTP 失败
- **THEN** Go MUST NOT 用基础轨列表写入 Pro 键

#### Scenario: 推理结束后不再回调重训完成

- **WHEN** prediction 完成一次成功的新增重建与推理
- **THEN** prediction MUST NOT 再向 voice 发送重训完成回调

#### Scenario: 成功响应不再给出加一分钟占位

- **WHEN** 该宝宝喂养或睡眠间隔多为数小时，且 infer 或 deliver 后的成功预测可读
- **THEN** 对应根的 `nextAt` MUST 明显晚于当前时刻之后 60 秒
- **AND** 胜出叶子 expect 若存在，MUST NOT 为个位数秒或个位数用量

#### Scenario: 成功 alerts 不含 overdue

- **WHEN** infer 或 deliver 成功且返回 `alerts`
- **THEN** 列表中 MUST NOT 出现 `code=overdue`

#### Scenario: 成功响应不写 Pro 键

- **WHEN** infer 或 deliver 学习推理成功
- **THEN** 响应 MUST 能解析出直接给出的 unix 秒 `nextAt`
- **AND** Python MUST NOT 因该次成功改写 Pro Redis

#### Scenario: 关推演取数为只读

- **WHEN** Go 因关推演向 prediction 取数
- **THEN** 请求 MUST 使用 `mutation=none`
- **AND** MUST NOT 把旧权重视为已吸收新的历史记录

#### Scenario: 成功 nextAt 与 startTime 同量级

- **WHEN** infer 或 deliver 成功且某非预约根带正 `nextAt` 与 `lastStart`
- **THEN** 二者 MUST 同为与历史 `startTime` 相同量级的 unix 秒
- **AND** MUST NOT 出现比 `lastStart` 多数个数量级的 `nextAt`

#### Scenario: 重建后成功响应重新带上机器学习时刻

- **WHEN** 该宝宝非预约不少于 30 条，当前版本模型已按秒级 ML 窗重建，且至少一根已发生非预约仍能给出未来时刻
- **THEN** infer 或 deliver 成功响应 MUST 含该根与 `startTime` 同量级的 unix 秒 `nextAt`
- **AND** MUST NOT 因时刻头爆炸返回空的非预约 `events` 列表

#### Scenario: 有子根带出胜出子

- **WHEN** 喂养根下配方奶的未来 `nextAt` 早于母乳，且 infer 或 deliver 成功
- **THEN** 成功响应 MUST 只含该喂养根一条机器学习结果
- **AND** 该条 MUST 含 `leafEventId` 指向配方奶
- **AND** 该条 `nextAt` MUST 等于配方奶自己给出的预测时刻

### Requirement: 内部预测 GET 可选 wxId

`GET /voice/internal/api/predict/imminent/pending` 与 `GET /voice/internal/api/predict/active-eta` MUST 继续接受 `deviceNo`。当查询带正 `wxId` 时，Go MUST 按该 wx 的已存选用轨返回对应数据（无记录默认基础；选用 Pro 但权益已失效则基础）；不带 `wxId` 时 MUST 返回基础轨。选用 Pro 且该轨键为空时，Go MUST 返回空列表，MUST NOT 回填基础轨。`python-ai-talk` 在持有正 `wxId` 时 MUST 传递该参数，MUST NOT 在 talk 侧按 Pro 权益改写选轨结果。

#### Scenario: 带 wxId 选轨

- **WHEN** talk 预测问答已知正 `wxId` 并请求 imminent GET
- **THEN** 请求 MUST 同时带 `deviceNo` 与 `wxId`

#### Scenario: 无 wxId 仍基础轨

- **WHEN** 内部 GET 仅带 `deviceNo`
- **THEN** 响应 MUST 为基础轨数据
- **AND** MUST NOT 因宝宝上存在其他 Pro 账号而改返 Pro 轨

#### Scenario: 已开通未选用仍基础轨

- **WHEN** 内部 GET 带正 `wxId`，该 wx 持有有效 Pro 但已存选用为基础或尚无记录
- **THEN** 响应 MUST 为基础轨数据

#### Scenario: 选用 Pro 且 Pro 键为空

- **WHEN** 内部 GET 带正 `wxId`，该 wx 已选用 Pro 且权益有效，但 Pro imminent 键为空
- **THEN** 响应 MUST 为空 events 列表
- **AND** MUST NOT 返回基础轨列表

### Requirement: prediction 只读状态内部契约

Go 调用 prediction 只读状态 MUST 携带 `deviceNo` 与内部密钥。成功响应 MUST 含 `trained`、`reason`、`trainedAt`、`version`，并 MUST 含门槛进度、学习健康与中文 `message`。进度 MUST 能区分当前条数已知与未知。健康 MUST 至少能读出三类学习头更新次数与最后学到的历史标识。Go MUST NOT 用 train 或 infer 探活。

#### Scenario: 状态成功可解析进度与中文

- **WHEN** Go 携带内部密钥查询某宝宝只读状态且 HTTP 成功
- **THEN** 响应 MUST 能解析出 `trained`、门槛进度与中文 `message`
- **AND** `trained` 为真时 MUST 能解析出学习健康字段

#### Scenario: 旧字段保持兼容

- **WHEN** 调用方只读取 `trained`、`reason`、`trainedAt`、`version`
- **THEN** 这些字段 MUST 仍存在且语义与既有只读状态一致
- **AND** 新增字段 MUST NOT 要求调用方先升级才能判断是否已有可用模型

#### Scenario: 进度未知不得当 0 条

- **WHEN** 只读状态因拉历史失败而无法计数
- **THEN** 契约 MUST 能区分「未知」与「0 条」
- **AND** `message` MUST 为中文并说明进度暂时查不到

### Requirement: prediction deliver 内部契约

Go 调用 `POST /v1/internal/deliver` MUST 携带 `deviceNo` 与内部密钥。请求 MAY 含 `mutation`（create|update|delete|ensure|switch|none）、`createdNonAppointment` 与正 `wxId`。当 `mutation=create` 且本次为非预约新增时，请求 MUST 携带该条学习所需字段：`historyId`、`eventId`、`eventNumber`、`startTime`、`endTime`。无密钥 MUST 拒绝。成功时 prediction MUST 返回预测 JSON，MUST NOT 写 Pro Redis，MUST NOT PUBLISH `app:predict:pro:notify`。Go 写回成功后若带正 `wxId`，Go MUST 自行做 after-write 补发，MUST NOT 要求 prediction 写 Go 业务库。关/开推演后的取数 MUST 使用 `mutation=none`，MUST NOT 要求携带历史行字段。新增送达成功后，prediction MUST 已按当时 ML 窗重建，MUST NOT 只吸收这一条增量。

#### Scenario: 切轨送达带 wxId

- **WHEN** Go 因切到 Pro 且结果为空向 prediction 取数并带正 `wxId`
- **THEN** Go MUST 在写回成功后对该 wx 做进窗补发
- **AND** prediction MUST NOT 自行对用户扇出临近提醒

#### Scenario: 新增送达携带该条记录

- **WHEN** Go 在非预约 history 新增成功后通知 prediction 学习
- **THEN** 请求 MUST 含该条 `historyId`、`eventId`、`eventNumber`、`startTime` 与 `endTime`
- **AND** prediction MUST 能从当时 ML 窗读到该条并完成当次近窗重建，而不再为这一条去翻页拉 history

#### Scenario: 关推演送达为只读推理

- **WHEN** Go 在关闭根集合写入成功后向 prediction 取数
- **THEN** 请求 MUST 能识别为 `mutation=none`
- **AND** MUST NOT 要求携带 `historyId` 等新增学习字段

### Requirement: Go 写回 Pro 键内部契约

刷新快照、history CUD、关/开推演、ensure 与切到 Pro 需要更新 Pro 数字时，Go MUST 调用 prediction 取得 JSON，再裁定并写入 Pro Redis 键，MUST NOT 再要求 Python 写这些键。写入 pending、展示或叫醒的 `nextAt` MUST 为与当前 unix 秒同一量级。上一份展示中非 unix 秒量级的旧 `nextAt` MUST 立即作废，MUST NOT 套 1 小时留旧。成功写回后 Go MUST PUBLISH `app:predict:pro:notify`，载荷 MUST 为裁定后的展示 JSON。CUD 后写回失败时 Pro pending MUST 保持空，MUST NOT 用基础轨回填。关闭集合读取失败 MUST NOT 单独构成写回失败。写回 MUST 按根保存 Python 给出的 `nextAt`、可选 `leafEventId` 与 expect，MUST NOT 因目录 `mergePredict=true` 剥掉 expect。

#### Scenario: 刷新后由 Go PUBLISH

- **WHEN** 已选用 Pro 的快照刷新触发异步重算且裁定成功
- **THEN** Go MUST 写回展示键
- **AND** MUST PUBLISH 裁定后的展示
- **AND** Python MUST NOT 为此次重算写 Pro 键

#### Scenario: CUD 失败不回填基础轨

- **WHEN** CUD 已清空 Pro imminent，随后 prediction HTTP 失败或 Go 写回失败
- **THEN** Go MUST NOT 用基础轨列表写入 Pro 键

#### Scenario: 关闭集合读失败仍写回

- **WHEN** CUD 已清空 Pro imminent，随后 Python 返回可用 JSON，但关闭集合 Redis 读取失败
- **THEN** Go MUST 按全部根推演开启继续写回 pending 与展示
- **AND** MUST NOT 仅因该次读取失败让 Pro pending 保持空

#### Scenario: 写回不保留非 unix 秒旧猜

- **WHEN** 上一份展示某机器学习根 `nextAt` 不是与当前时刻同一量级的 unix 秒，随后写回成功
- **THEN** 新展示与 pending MUST NOT 再含该非 unix 秒 `nextAt`
- **AND** MUST NOT 仅因 `now - 旧 nextAt` 仍小于等于 3600 而留下该旧值

#### Scenario: 原先合并根写回仍保留 expect

- **WHEN** 喂养根目录标记为合并预测，Python 给出该根正 `nextAt`、胜出子与正 expect，随后写回成功
- **THEN** 展示与 pending MUST 仍含该 expect
- **AND** MUST 仍能读出胜出子 `leafEventId`

### Requirement: 展示事件可带漏记点契约

Go 写回的 Pro 展示 `events` 项 MAY 含 `missedTips`，值为 unix 秒数组，最多 3 个，按时间升序。无漏记时 MUST 省略或给空数组。pending 叫醒项 MUST NOT 要求携带 `missedTips`。

#### Scenario: 换猜后展示带最近漏记点

- **WHEN** 某桶旧猜因超过 1 小时被新 `nextAt` 替换并写回展示
- **THEN** 该展示事件 MUST 能读到被替换的旧猜秒值
- **AND** `missedTips` MUST NOT 超过 3 个

### Requirement: 预测推演关闭根 SHALL 按宝宝上报并持久化

已登录客户端 MUST 能按 `deviceNo` 上报当前关闭推演的根 `eventId` 全量集合。Go MUST 按宝宝覆盖写入该集合，MUST NOT 按 `wxId` 分存。空列表 MUST 表示全部根推演开启。上报成功且该宝宝仍有有效 Pro 绑定时，Go MUST 异步向 prediction 取数且 `mutation=none`，再按关闭集合过滤 Pro pending 并写回展示与推送键，MUST NOT 等待该重算完成才返回上报 HTTP。未登录 MUST 拒绝。写回后的展示快照 MUST 仍可含关闭根。

#### Scenario: 关闭根上报后触发 Pro 重写

- **WHEN** 已登录用户关闭某根推演并成功上报该宝宝关闭集合
- **THEN** Go MUST 持久化该集合
- **AND** MUST 异步取数并写回，且不得把这次当成新增学习

#### Scenario: 空集合表示全部开启

- **WHEN** 客户端上报关闭集合为空
- **THEN** Go MUST 将该宝宝视为无关闭根
- **AND** 随后写键 MUST NOT 仅因关闭集合丢掉已算出的开启桶

#### Scenario: 关根后展示仍可含该根

- **WHEN** 已登录用户关闭某根推演，随后 Pro 写回成功，且该根仍有未来正 `nextAt`
- **THEN** 展示快照 `events` MUST 仍可含该根或其子桶
- **AND** Pro pending MUST NOT 再含该根或其子桶

### Requirement: Pro ML 历史窗 Redis 契约

Go MUST 为有效 Pro 宝宝维护专用 Redis 窗，内容为去掉预约后按发生时刻最近最多 1000 条非预约。该键 MUST 无 TTL。`python-prediction` MUST 只读该窗取训推样本。该宝宝已无任何有效 Pro 绑定，或宝宝号迁移时，Go MUST 立刻删除对应窗。窗 miss 时 Go MUST 能回源 MySQL 重建一次。

#### Scenario: 切 Pro 或开通后窗可读

- **WHEN** 宝宝完成 Pro 开通 ensure，或用户切到 Pro 且需要训推
- **THEN** 随后 Python 读取该宝宝 ML 窗 MUST 能得到当时近最多 1000 条非预约
- **AND** MUST NOT 要求 Python 自己打 history 分页库预热

#### Scenario: Pro 到期立刻删窗

- **WHEN** 该宝宝全部绑定 wx 均已无有效 Pro
- **THEN** Go MUST 删除该宝宝 ML 窗
- **AND** MUST NOT 继续保留该无 TTL 键

### Requirement: history 全量 list 缓存与翻页 Redis 契约

`history:record:list:{deviceNo}` MUST 缓存该宝宝含预约的全量历史，TTL MUST 为 6 小时。`GET /device/history/api/list` 与 `GET /device/history/api/v2/list` MUST 优先读该缓存，命中后在服务端按既有分页、时间过滤与 `id` 倒序切页。HTTP 路径、字段、分页参数与响应形状 MUST 保持不变。缓存 miss 时 MUST 回源 MySQL 并回填。

#### Scenario: 翻页命中缓存不再按页打库

- **WHEN** 该宝宝全量 list 缓存仍有效，客户端请求 v1 或 v2 list 的某一页
- **THEN** 响应 MUST 与按库分页相同的当前页与 total
- **AND** MUST NOT 为该次命中再按页查询 MySQL

#### Scenario: 缓存未命中回源并回填

- **WHEN** 全量 list 缓存不存在，客户端请求 v1 或 v2 list
- **THEN** 系统 MUST 从 MySQL 取得权威历史并回填缓存
- **AND** 响应 MUST 仍返回该次请求对应的分页结果

