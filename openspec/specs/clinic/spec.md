# clinic

## Purpose

喂养建议 clinic 咨询、流式思考、反馈与同步 HTTP 的行为规格。 Clinic graph and tip-retirement boundaries for parenting advice.

<!-- migrated-from: clinic-consultation, clinic-feedback, clinic-stream, clinic-sync-http, clinic-thinking-stream, implicit-suggestion-feedback, nl-history-via-clinic, retire-explicit-feedback, retire-tip-python, tip-feedback, tip-generation -->

## Requirements

### Requirement: 胖宝诊疗流式接口

系统 SHALL 提供 `/v1/clinic/stream` HTTP POST 接口，支持 SSE 流式响应，接收诊疗问题和设备编号，返回流式诊疗建议。

#### Scenario: 成功返回流式诊疗结果
- **WHEN** 客户端发送 POST 请求到 `/v1/clinic/stream`，body 包含 `{"question": "宝宝最近有点拉肚子", "deviceNo": "test123", "model": {"provider": "deepseek", "name": "deepseek-chat", "maxInFlight": 3}}`
- **THEN** 服务返回 HTTP 200，Content-Type 为 `text/event-stream`，流式返回包含 thinking 和 answer 的 JSON 对象

#### Scenario: 流式响应格式
- **WHEN** 服务返回流式响应
- **THEN** 每个 SSE 事件包含 `{"type": "thinking", "content": "..."}` 或 `{"type": "answer", "content": "..."}`

#### Scenario: 失败 - 缺少必要参数
- **WHEN** 客户端发送 POST 请求到 `/v1/clinic/stream`，body 缺少 `question` 或 `deviceNo` 字段
- **THEN** 服务返回 HTTP 400，响应 body 包含错误信息

### Requirement: 向量检索增强诊疗

系统 SHALL 在胖宝诊疗场景中使用向量检索增强 LLM 回答，从 Chroma 向量库中检索相关母婴知识。

#### Scenario: 检索相关知识
- **WHEN** 用户提问"宝宝拉肚子怎么办"
- **THEN** 系统从向量库中检索与"拉肚子"相关的母婴知识，并作为 context 传递给 LLM

#### Scenario: 无相关知识
- **WHEN** 用户提问的问题在向量库中无匹配知识
- **THEN** 系统仅使用历史数据和宝宝画像作为 context

### Requirement: 历史数据获取

系统 SHALL 根据用户提问智能判断需要拉取的历史数据范围，并从 history-service 获取。

#### Scenario: 获取近期喂养记录
- **WHEN** 用户提问"宝宝最近食欲不好"
- **THEN** 系统拉取最近 7 天的喂养记录

#### Scenario: 获取特定时间段记录
- **WHEN** 用户提问"昨天宝宝吃了什么"
- **THEN** 系统拉取昨天的喂养记录

### Requirement: 宝宝画像获取

系统 SHALL 从 device-service 获取宝宝的生日信息。

#### Scenario: 成功获取宝宝画像
- **WHEN** 服务收到诊疗请求
- **THEN** 系统从 device-service 获取宝宝生日信息，计算宝宝年龄

#### Scenario: 获取宝宝画像失败
- **WHEN** 从 device-service 获取宝宝画像失败
- **THEN** 系统继续处理请求，但不使用宝宝年龄信息
---
---

### Requirement: 诊疗回答返回 answerId

系统 SHALL 在诊疗流式回答完成时，返回包含 answerId 的 done 事件。

#### Scenario: 诊疗回答完成返回 answerId
- **WHEN** 诊疗流式回答生成完成
- **THEN** 系统发送 `{"type": "done", "answerId": <id>}` 事件

### Requirement: 接收诊疗回答反馈

系统 SHALL 提供 `/v1/clinic/feedback` 接口，接收诊疗回答的用户反馈。

#### Scenario: 成功接收诊疗反馈（点赞）
- **WHEN** 用户对诊疗回答点赞，调用 `/v1/clinic/feedback`，feedback=1
- **THEN** 系统返回 200 状态码，相关知识的质量分提升

#### Scenario: 成功接收诊疗反馈（点踩）
- **WHEN** 用户对诊疗回答点踩，调用 `/v1/clinic/feedback`，feedback=-1
- **THEN** 系统返回 200 状态码，相关知识的质量分降低

#### Scenario: 无效的反馈值
- **WHEN** 用户提交 feedback 值不是 1 或 -1
- **THEN** 系统返回 400 状态码，提示无效的反馈值

### Requirement: 诊疗会话持久化存储

Go 服务 SHALL 将诊疗会话存储到 MySQL 数据库，包含问题、回答和反馈信息。

#### Scenario: 诊疗会话落库
- **WHEN** 诊疗回答生成完成
- **THEN** Go 服务将会话信息（question、answer）插入 clinic_session 表

#### Scenario: 反馈更新到数据库
- **WHEN** 用户提交诊疗反馈
- **THEN** Go 服务更新 clinic_session 表的 feedback 和 feedback_at 字段
---
---

### Requirement: 诊疗流式接口实现方式

诊疗流式接口 `/v1/clinic/stream` SHALL 使用 LangGraph StateGraph 编排替代手写逻辑，并增加动态历史范围判断能力。

#### Scenario: 使用 LangGraph 编排
- **WHEN** 接收到诊疗请求
- **THEN** 系统 SHALL 调用 clinic_graph 执行诊疗流程
- **AND** 不 SHALL 使用手写函数调用链处理流程

#### Scenario: 动态判断历史范围
- **WHEN** 用户提交诊疗问题"宝宝最近吃得少怎么办"
- **THEN** 系统 SHALL 先调用 LLM 判断需要的事件ID和时间范围
- **AND** 根据判断结果调用 filter API 拉取对应历史记录
- **AND** 不 SHALL 拉取全量历史记录

#### Scenario: SSE 流式响应格式不变
- **WHEN** clinic_graph 返回流式结果
- **THEN** SSE 事件格式 SHALL 保持不变（type: thinking/answer, content: 内容）
- **AND** 前端无需任何修改

#### Scenario: 诊疗系统提示词内容不变
- **WHEN** 构建 clinic 场景的系统提示词
- **THEN** 提示词内容 SHALL 复用 go_ai_talk 的 aiClinic.systemPrompt
- **AND** 仍包含宝宝信息、历史记录、相关知识三个上下文部分

### Requirement: 诊疗流式响应格式

系统 SHALL 在诊疗流式响应中新增 done 事件，包含 answerId 字段。

#### Scenario: 流式响应包含 thinking 事件
- **WHEN** 诊疗 LLM 正在思考
- **THEN** 系统发送 `{"type": "thinking", "content": "..."}` 事件

#### Scenario: 流式响应包含 answer 事件
- **WHEN** 诊疗 LLM 生成回答内容
- **THEN** 系统发送 `{"type": "answer", "content": "..."}` 事件

#### Scenario: 流式响应包含 done 事件（新增）
- **WHEN** 诊疗回答生成完成
- **THEN** 系统发送 `{"type": "done", "answerId": <id>}` 事件，其中 <id> 为诊疗会话的数据库 ID

### Requirement: Go 侧 TipStream 客户端

Go 服务 SHALL 在 `PythonAIClient` 中新增 `TipStream` 方法，调用 Python 的 `/v1/tip/stream` 接口。

#### Scenario: Go 调用 Python 生成小贴士
- **WHEN** Go 服务接收到事件触发小贴士生成
- **THEN** `PythonAIClient.TipStream` 方法调用 Python `/v1/tip/stream` 接口，获取 SSE 流式响应

### Requirement: Go 侧诊疗反馈接口

Go 服务 SHALL 提供 `/clinic/feedback` 接口，接收 Flutter 客户端的诊疗反馈，并同步到 Python 服务。

#### Scenario: Flutter 提交诊疗反馈
- **WHEN** Flutter 客户端调用 Go 的 `/clinic/feedback` 接口
- **THEN** Go 服务将反馈写入数据库，并调用 Python 的 `/v1/clinic/feedback` 接口
---

### Requirement: 非流式 clinic 与 stream 同源

系统 SHALL 在提供 `/v1/clinic/stream` 的同时提供非流式 `POST /v1/clinic`，二者 MUST 共用 `clinic_graph` 与 `ClinicRequest` 字段语义。非流式细节以 capability `clinic-sync-http` 为准。

#### Scenario: stream 路径保持
- **WHEN** 客户端调用 `/v1/clinic/stream`
- **THEN** 系统 SHALL 仍以 SSE 返回 thinking 与 answer
- **AND** SHALL NOT 改走 intent_graph
---

### Requirement: 非流式陪伴接口

系统 SHALL 提供 `POST /v1/clinic` HTTP 接口，接收与 `/v1/clinic/stream` 相同的 `ClinicRequest`（`question`、`device_no`、`model`），同步返回陪伴回答。响应 MUST 为陪伴外壳（至少包含非空 `answer` 文本，以及可用于反馈的 `answer_id` 若该次生成有 id），MUST NOT 使用 `IntentResponse` 的 `target_type`/`action`/`events` 作为主契约。该接口 SHALL 使用与 stream 相同的 `clinic_graph` 数据准备与生成能力（`ainvoke` 或等价同步路径），SHALL NOT 调用 `intent_graph`。

#### Scenario: 同步成功返回 answer
- **WHEN** 客户端 POST `/v1/clinic`，body 含有效 `question` 与 `device_no` 及 `model`
- **THEN** 服务返回 HTTP 200
- **AND** JSON 含非空 `answer`（或约定兜底文案）
- **AND** 响应 MUST NOT 把 `target_type` 设为 `feeding`

#### Scenario: 与 stream 共用 clinic 图
- **WHEN** 非流式 `/v1/clinic` 执行
- **THEN** 系统 SHALL 走 `clinic_graph`（含会话、可选历史与生成）
- **AND** SHALL NOT 执行喂养向量匹配或 history add

#### Scenario: 缺少必要参数
- **WHEN** body 缺少 `question` 或 `device_no`
- **THEN** 服务 SHALL 返回 4xx 校验错误
---

### Requirement: clinic_graph 执行过程流式思考展示

系统 SHALL 将 `clinic_graph` 的执行方式从 `graph.ainvoke()` 改为 `graph.astream()`，在每个节点开始执行时推送 `thinking` 类型的 SSE 事件，让用户实时感知 AI 的思考过程。

#### Scenario: 诊疗请求触发节点级思考事件流
- **WHEN** 客户端调用 `/v1/clinic/stream` 接口发起诊疗请求
- **THEN** 系统 SHALL 依次推送以下 SSE 事件：judge_data_requirement 节点的 thinking 事件 → fetch_history 节点的 thinking 事件 → search_vectors 节点的 thinking 事件 → fetch_baby_profile 节点的 thinking 事件 → LLM 流式回答的 answer 事件 → [DONE] 结束标记

#### Scenario: 节点思考文案映射
- **WHEN** clinic_graph 的各节点开始执行
- **THEN** 系统 SHALL 推送对应中文思考文案：judge_data_requirement → "正在分析需要哪些历史数据..."、fetch_history → "正在拉取最近的喂养记录..."、search_vectors → "正在检索知识库中的相关知识..."、fetch_baby_profile → "正在获取宝宝画像信息..."、LLM 开始 → "正在生成回答..."

#### Scenario: 节点执行失败时思考流程不中断
- **WHEN** clinic_graph 中某个节点（如 search_vectors）执行失败但有 fallback
- **THEN** 系统 SHALL 推送该节点的 thinking 事件后继续执行后续节点，不中断思考事件流

#### Scenario: thinking 事件与 answer 事件格式一致
- **WHEN** 系统推送 SSE 事件
- **THEN** thinking 事件和 answer 事件 SHALL 使用相同的 JSON 结构 `{"type": "thinking|answer", "content": "..."}`，前端可统一处理
---
---

### Requirement: Rejection blocks Q&A fast path for the current turn

当三态判定结果为 `rejected` 时，系统 SHALL 在本轮 clinic 状态中设置禁捷径信号（如 `block_fast_path=true`），使得本轮不得命中并返回全局 Q&A 缓存答案，MUST 继续完整数据准备与生成路径（除非其它既有结束条件）。`accepted`、`unclear` 或无待判定建议时，SHALL NOT 仅因此设置该禁捷径信号。

#### Scenario: Rejected sets block_fast_path
- **WHEN** 上一条建议待判定且本轮判定为 `rejected`
- **THEN** clinic state SHALL 携带禁捷径信号，且本轮 Q&A 检索/命中被跳过

#### Scenario: Unclear does not block fast path
- **WHEN** 判定为 `unclear`
- **THEN** 系统 SHALL NOT 仅因该判定设置禁捷径信号

### Requirement: Rejection demotes linked Q&A entry

当判定为 `rejected` 且上一条建议带有非空 `qa_match_id` 时，系统 SHALL 对该问答条目执行质量分下调；该行为可与通识 `knowledge_ids` 飞轮并存。

#### Scenario: Rejected QA answer demotes entry
- **WHEN** 判定为 `rejected` 且 `qa_match_id` 非空
- **THEN** 系统对该 id 执行负面质量更新且不中断主流程
---

### Requirement: Query utterances must not vector-commit as feeding

当用户文本呈现历史查询意图（如询问上次/什么时候/分别/多少等）时，系统 SHALL NOT 将意图定为 feeding 落库；SHALL 将 `op` 定为 `read`（或 `target_type=history`）并在意图图内答题。

#### Scenario: Last poop time is not feeding
- **WHEN** 用户输入类似「上一次拉屎是什么时候」
- **THEN** 系统 SHALL 走查记录路径（分类或意图缓存）
- **AND** SHALL NOT 定为 feeding create
- **AND** SHALL NOT 进入 clinic agent

#### Scenario: Record utterance can still be feeding
- **WHEN** 用户输入类似「拉屎了」或「记录拉屎」且无查询句式
- **THEN** 系统仍 MAY 经意图缓存或分类得到 create

### Requirement: History intent routes to clinic agent

当意图分类结果为查记录（`history` / `op=read`）时，意图图 SHALL 在本图内按已定事件拉取历史并用模板填写 `content`，SHALL NOT 进入 `call_clinic_agent`，SHALL NOT 调用历史答题 LLM。

#### Scenario: History uses intent graph fetch
- **WHEN** 路由看到查记录意图
- **THEN** 下一节点 SHALL 为拉史与生成回答
- **AND** SHALL NOT 为 `call_clinic_agent`

### Requirement: Clinic answers factual last-event questions from history

当用户经 **clinic** 入口提问查记录类问题时，clinic 生成仍 SHALL 以喂养历史为准回答时间点；对「分别」类多事件问题 SHALL 分别给出各事件最近一次时间；无记录时 SHALL 明确说明没有记到。意图入口的查记录由意图图负责，不经本条 clinic 路径。

#### Scenario: Single last-event time via clinic
- **WHEN** 用户向 `/v1/clinic` 或 `/clinic/stream` 问某一事件上次时间且历史中有该事件
- **THEN** 回答 SHALL 基于该历史时间点而非臆造

### Requirement: History events in prompts are field-trimmed

向 LLM 注入喂养历史时，系统 SHALL 采用下列之一：（1）共享紧凑聚合文本（日历日 × 事件名·时刻与总量，史行不含 eventId）；或（2）仅保留 eventName、eventNumber、startTime、endTime、remark 等约定字段的裁剪列表（缺失则省略）。clinic 在 `needs_history` 为真时的主喂养史块 SHALL 使用共享紧凑聚合文本。SHALL NOT 把无关元数据整包塞入查记录/clinic 提示；SHALL NOT 再使用已删除的薄按日汇总函数作为 clinic 注入形态。

#### Scenario: Clinic needs-history uses shared compact

- **WHEN** clinic_answer（或共用注入）在 needs_history 为真时格式化喂养史
- **THEN** 主喂养史块为共享紧凑聚合文本
- **AND** MUST NOT 依赖 `build_daily_history_summary`

#### Scenario: Trimmed history JSON still allowed on other paths

- **WHEN** 非 clinic 主归纳路径仍使用字段裁剪列表注入
- **THEN** 每条记录仅含约定字段子集
---

### Requirement: Python tip module and API removed

Python 服务 MUST NOT 再提供 tip agent（`app/tip` 图/节点/提示词）及 `POST /v1/tip/stream`（或等价 tip 流式路由）。路由汇总 MUST NOT 挂载 tip router。

#### Scenario: Tip stream route absent

- **WHEN** 客户端请求 `POST /v1/tip/stream`
- **THEN** 本服务 MUST NOT 将该路径注册为有效业务路由

#### Scenario: Tip package absent from runtime imports

- **WHEN** 检查应用路由与图注册
- **THEN** MUST NOT 再 import 或 compile `tip_graph` 作为存活入口
---

### Requirement: 小贴士反馈按钮展示

Flutter 小贴士组件右下角 SHALL 展示两个反馈按钮：手指向上图标（表示认同小贴士）和手指向下图标（表示不认同小贴士）。

#### Scenario: 反馈按钮初始展示
- **WHEN** 小贴士内容展示完成（done 状态）
- **THEN** Flutter SHALL 在小贴士组件右下角展示 👍 和 👎 两个反馈按钮，均为可点击状态

### Requirement: 反馈按钮点击交互

用户点击反馈按钮后，该按钮 SHALL 变灰（不可点击），仅保留用户选择的反馈按钮（隐藏未选中的按钮），并展示 toast 提示。

#### Scenario: 点击认同按钮
- **WHEN** 用户点击 👍 按钮
- **THEN** Flutter SHALL 将 👍 按钮变灰不可点击，隐藏 👎 按钮，展示 toast 提示"感谢反馈"，并发起反馈请求到 Go `/tip/feedback` 接口

#### Scenario: 点击不认同按钮
- **WHEN** 用户点击 👎 按钮
- **THEN** Flutter SHALL 将 👎 按钮变灰不可点击，隐藏 👍 按钮，展示 toast 提示"感谢反馈"，并发起反馈请求到 Go `/tip/feedback` 接口

#### Scenario: 反馈后不可更改
- **WHEN** 用户已点击某个反馈按钮并完成反馈
- **THEN** Flutter SHALL NOT 允许再次点击或更改反馈

### Requirement: 反馈数据存储

Go history service SHALL 接收 Flutter 的反馈请求，将反馈结果记录到 `ai_voice_history.tip` 表，存储字段包含：事件id、事件名、宝宝月龄、wx.id、反馈内容、反馈结果。

#### Scenario: 存储认同反馈
- **WHEN** Flutter 发送反馈请求，feedback_result=1（认同）
- **THEN** Go history service SHALL 更新 ai_voice_history.tip 表对应记录的 feedback_result=1、feedback_at=当前时间戳

#### Scenario: 存储不认同反馈
- **WHEN** Flutter 发送反馈请求，feedback_result=-1（不认同）
- **THEN** Go history service SHALL 更新 ai_voice_history.tip 表对应记录的 feedback_result=-1、feedback_at=当前时间戳

#### Scenario: 反馈请求包含完整上下文
- **WHEN** Flutter 发送反馈请求
- **THEN** 请求 SHALL 包含 tip_id（小贴士记录ID）和 feedback_result（1 或 -1），Go history service SHALL 据此更新对应记录

### Requirement: 反馈频率限制

系统 SHALL 对同一用户（device_no）的反馈频率进行限制，5 分钟内最多提交 3 次反馈。

#### Scenario: 正常频率反馈
- **WHEN** 用户在 5 分钟内提交第 3 次反馈
- **THEN** 系统正常处理反馈

#### Scenario: 超过频率限制
- **WHEN** 用户在 5 分钟内提交第 4 次反馈
- **THEN** 系统返回 429 状态码，提示频率限制
---
---

### Requirement: 新增事件触发小贴士生成

系统 SHALL 在 Flutter 端接收到历史 WebSocket 新增事件通知（type=create）时，自动触发小贴士生成请求。编辑事件（type=update）和删除事件（type=delete）SHALL NOT 触发小贴士。

#### Scenario: 按钮新增事件触发小贴士
- **WHEN** 用户通过事件按钮新增一条喂养记录，Flutter 端收到 WS 新增事件通知
- **THEN** 系统 SHALL 自动发起小贴士生成请求到 Go history service 的 `/tip/generate` 接口

#### Scenario: 语音球新增事件触发小贴士
- **WHEN** 用户通过语音球对话触发新增事件，Flutter 端收到 WS 新增事件通知
- **THEN** 系统 SHALL 自动发起小贴士生成请求到 Go history service 的 `/tip/generate` 接口

#### Scenario: 编辑事件不触发小贴士
- **WHEN** 用户编辑已有历史记录，Flutter 端收到 WS 更新事件通知（type=update）
- **THEN** 系统 SHALL NOT 发起小贴士生成请求

### Requirement: 1 小时去抖控制

Go history service SHALL 基于 Redis 按 `deviceNo` 控制小贴士触发频率，1 小时内仅触发一次。去抖间隔 SHALL 可通过配置动态调整。

#### Scenario: 首次触发成功
- **WHEN** 设备 deviceNo=A 首次请求小贴士生成
- **THEN** Go history service SHALL 在 Redis 中设置 key `tip:debounce:A`（TTL 3600 秒），并继续执行小贴士生成流程

#### Scenario: 1 小时内重复触发被拦截
- **WHEN** 设备 deviceNo=A 在 1 小时内再次请求小贴士生成
- **THEN** Go history service SHALL 返回去抖拦截响应，不执行小贴士生成流程

#### Scenario: 1 小时后去抖过期可再次触发
- **WHEN** 设备 deviceNo=A 的去抖 key 过期后再次请求小贴士生成
- **THEN** Go history service SHALL 重新设置去抖 key 并执行小贴士生成流程

### Requirement: tip_ai 额度统一管理

系统 SHALL 在 voice service 新增 `tip_ai` 额度类型，与 `voice_ai`/`clinic_ai` 统一管理。history service SHALL 通过 delegate HTTP 调用 voice service 检查和扣减 tip_ai 额度。

#### Scenario: 额度充足使用 deepseek 模型
- **WHEN** Go history service 检查 tip_ai 额度，返回 `Allowed=true`
- **THEN** 系统 SHALL 使用 deepseek 模型调用 Python 小贴士生成接口

#### Scenario: 额度用尽降级使用 zhipu 模型
- **WHEN** Go history service 检查 tip_ai 额度，返回 `Degraded=true`（额度用尽但允许降级）
- **THEN** 系统 SHALL 使用 zhipu 模型调用 Python 小贴士生成接口

#### Scenario: 额度完全不足拒绝请求
- **WHEN** Go history service 检查 tip_ai 额度，返回 `Allowed=false` 且 `Degraded=false`
- **THEN** 系统 SHALL 返回额度不足错误，不执行小贴士生成

#### Scenario: 流式成功完成后扣减额度
- **WHEN** Python 小贴士 SSE 流式输出成功完成
- **THEN** Go history service SHALL 调用 voice service 扣减 tip_ai 额度；流式失败时 SHALL NOT 扣减

### Requirement: Go history service 透传 SSE 并存储

Go history service SHALL 调用 Python `/v1/tip/stream` 获取 SSE 流，逐行透传给 Flutter。流式完成后 SHALL 异步存储 tip 记录到 `ai_voice_history.tip` 表。

#### Scenario: SSE 透传
- **WHEN** Flutter 请求 Go `/tip/generate` 接口
- **THEN** Go history service SHALL 调用 Python SSE 接口，将 thinking 和 answer 事件逐行透传给 Flutter，保持 SSE 格式不变

#### Scenario: 流式完成后存储 tip 记录
- **WHEN** Python SSE 流式输出完成（收到 [DONE]）
- **THEN** Go history service SHALL 将累积的完整 tip_content、event_id、event_name、baby_age_months、model_used、wx_id、created_at 存储到 ai_voice_history.tip 表

### Requirement: Flutter 小贴士组件悬浮展示与关闭

Flutter SHALL 以 Stack+Positioned 方式将小贴士组件悬浮在历史记录区域上方（覆盖遮挡），背景色 alpha 0.7（能看到历史记录透出来）。无内容时 SHALL NOT 展示组件（不占位）。小贴士内容 SHALL NOT 缓存，app 重启后 SHALL 处于无展示状态。右上角 SHALL 放关闭按钮（✕），点击后触发向上折叠动画（300ms），动画完成后清空内容并隐藏组件。

#### Scenario: 无内容时隐藏组件
- **WHEN** 小贴士状态为 idle（无内容）
- **THEN** Flutter SHALL 返回 `SizedBox.shrink()`，不占用任何空间

#### Scenario: 悬浮展示小贴士
- **WHEN** 小贴士状态为 streaming 或 done
- **THEN** Flutter SHALL 以 Stack+Positioned 方式悬浮在历史记录区域上方，背景色 alpha 0.7，最大高度 200，可滚动，自动滚动到底部显示最新内容

#### Scenario: app 重启后无展示
- **WHEN** 用户重启 app
- **THEN** 小贴士 provider SHALL 初始化为 idle 状态，不展示任何小贴士内容

#### Scenario: 点击关闭按钮触发折叠动画
- **WHEN** 用户点击小贴士右上角的 ✕ 关闭按钮
- **THEN** Flutter SHALL 触发向上折叠动画（AnimatedSize, 300ms, easeOut），高度从当前值收缩到 0，顶部不动

#### Scenario: 折叠动画完成后清空内容并隐藏
- **WHEN** 向上折叠动画完成
- **THEN** Flutter SHALL 清空小贴士内容（thinking/answer 置空），状态切回 idle，组件隐藏返回 SizedBox.shrink()

#### Scenario: 关闭后可再次触发
- **WHEN** 用户关闭小贴士后，1 小时去抖已过，再次新增事件
- **THEN** 小贴士 SHALL 再次出现，重新走 streaming → done 流程

### Requirement: 小贴士展示样式与诊疗一致

Flutter 小贴士组件的展示样式 SHALL 与诊疗界面中的单次回答一致，使用相同的 Markdown 渲染和流式文本展示逻辑。

#### Scenario: 流式阶段纯文本展示
- **WHEN** 小贴士正在流式接收（streaming 状态）
- **THEN** Flutter SHALL 以纯文本形式展示流式内容（与诊疗流式阶段一致）

#### Scenario: 完成后 Markdown 格式化
- **WHEN** 小贴士流式接收完成（done 状态）
- **THEN** Flutter SHALL 以 Markdown 格式化展示完整内容（复用 ClinicAnswerBody 组件逻辑）
---

### Requirement: Tip generation without general knowledge

tip 开场生成 MUST NOT 检索或注入 `mother_baby_knowledge` 通识摘录。回答依据事件名、可选喂养史摘要、宝宝画像/月龄与提示词即可。

#### Scenario: Tip stream without search_vectors

- **WHEN** 调用 tip 流式开场
- **THEN** 执行路径 MUST NOT 进入通识向量检索节点，且 prompt MUST NOT 依赖「知识库参考」块
---
