# llm-runtime

## Purpose

LLM 客户端调用链、提供商别名、流式 thinking、模型覆盖与兜底换模的行为规格。 Owns invoke/stream contracts shared by business graphs.

<!-- migrated-from: llm-agent-prompt-conventions, llm-fallback-chain, llm-json-parse, llm-native-stream-thinking, llm-provider-alias, llm-runtime-model-override, llm-thinking-sentence-cr, progressive-stream-thinking, progressive-thinking-node-compat, thinking-display-strip-ascii, thinking-subtitle-ascii-punct -->

## Requirements

### Requirement: Each LLM agent module has prompts/system.py

每个对外或共享的 LLM agent 模块（至少含 `growth_trajectory`、`care_alert`、`clinic`、`feeding`、以及 `shared` 中承载 needs_history / data_requirement 提示词的包）SHALL 在 `graphs/nodes/prompts/system.py`（或 shared 等价路径）提供模块级 system 提示词常量。系统 MUST NOT 再为这些 agent 依赖外置可写 `prompt.json` 飞轮文件作为 system 唯一来源。

#### Scenario: Care-alert system is a code constant

- **WHEN** care_alert 分析构建 system 提示词
- **THEN** 文案 SHALL 来自 `care_alert/.../prompts/system.py` 常量，而非读取 `data/care_alert/prompt.json`

#### Scenario: Shared judges use system.py constants

- **WHEN** `judge_needs_history` 或 `judge_data_requirement` 调用 LLM
- **THEN** 其 system 提示词 SHALL 引用 `shared/.../prompts/system.py` 中的常量

### Requirement: Chinese internal thinking and user-facing output

各模块 `system.py` 中的 system 提示词 SHALL 明确要求：内部思考（reasoning）使用中文；面向家长的自然语言与面向产品的结构化中文字段（如选项文案、摘要）使用中文。

#### Scenario: System prompt text includes Chinese-thinking constraint

- **WHEN** 读取任一存活 agent 的 `system.py` 主 system 常量
- **THEN** 正文 SHALL 包含要求内部思考（reasoning）使用中文的明确约束

### Requirement: External streaming APIs must stream the LLM

对客户端暴露的 SSE 或等价流式 HTTP 接口，用于生成主回答（或主 JSON 结果且对外推 thinking）的 LLM 调用 MUST 使用 `llm_client.stream`（或项目统一流式封装）。系统 MUST NOT 在此类接口上先 `invoke` 取得全文再伪装为 token/增量流。内部短判定（意图分类、needs_history、data_requirement、澄清解析等）MAY 使用 `invoke`。

#### Scenario: Clinic stream uses LLM stream

- **WHEN** 客户端调用 clinic 流式接口生成回答
- **THEN** 主回答路径 SHALL 经 `llm_client.stream`（或等价）产出增量

#### Scenario: Internal classify may invoke

- **WHEN** 意图分类节点调用 LLM
- **THEN** MAY 使用 `invoke`，且 MUST NOT 因此违反对外流式接口的 stream 要求

### Requirement: Conventions documented in openspec/project.md

上述 system.py 布局、中文思考、对外流式真 stream 约定 SHALL 写入 `openspec/project.md`（全局约束），供后续新建 agent 遵守。

#### Scenario: Project.md contains LLM agent section

- **WHEN** 阅读 `openspec/project.md`
- **THEN** SHALL 存在描述 LLM agent 提示词与流式约定的章节
---

### Requirement: Stream does not use fallback chain

对 `llm_client.stream`，系统 MUST NOT 按保底列表切换模型。系统 SHALL 仅使用调用方传入的唯一 model 发起流式请求；该次失败时 MUST 向上抛出。未传入可用 model 时，系统 MUST 抛出错误。

#### Scenario: Stream uses only request model
- **WHEN** stream 收到合法 model 配置
- **THEN** 系统仅使用该配置发起流式调用
- **AND** 即使该次因可恢复错误失败，也不尝试其它模型

#### Scenario: Stream without model fails
- **WHEN** stream 未收到可用 model 配置
- **THEN** 系统抛出错误
- **AND** 不读取保底列表

### Requirement: Required model on streaming HTTP contracts

clinic 等流式/同步陪伴请求的 `model` 字段 SHALL 为**可选**。Go MAY 省略 `model`。缺省时 Python MUST 接受请求，MUST NOT 因缺 `model` 校验失败；实际上游选型 SHALL 遵循临时 runtime（见 `llm-runtime-model-override`）。系统 MUST NOT 在缺省时回落保底换模列表。本要求与「Required model on LLM HTTP contracts」一致。

#### Scenario: Clinic without model accepted

- **WHEN** clinic 请求未带 model
- **THEN** 请求校验 MUST 通过
- **AND** MUST NOT 发起依赖保底列表的 LLM 换模；上游 SHALL 使用临时 runtime

#### Scenario: Clinic with model still accepted

- **WHEN** clinic 请求带合法 model
- **THEN** 请求校验 MUST 通过
- **AND** 该 model 可写入 state/日志，但对临时阶段实际上游选型无约束力

#### Scenario: Clinic without model rejected
- **WHEN** clinic 请求未带 model
- **THEN** 请求校验失败（或等价明确错误）
- **AND** 不发起依赖保底列表的 LLM stream


### Requirement: No VIP logic in Python

系统 MUST NOT 根据 VIP 或会员状态选择模型；是否传入何种 model 完全由调用方（Go）决定。Python MUST NOT 实现 VIP 分支选模。

#### Scenario: Request model is the only model used
- **WHEN** 调用方传入任意合法 model 配置
- **THEN** 系统仅使用该配置发起 LLM 调用
- **AND** 不因业务侧是否 VIP 而改换模型

### Requirement: Invoke uses only request model

对 `llm_client.invoke`，系统 SHALL 仅使用调用方传入的唯一合法 `model`（含 provider 与 name）发起一次请求。系统 MUST NOT 按保底列表或其它本地目录切换到不同的 `(provider, name)`。该次失败时 MUST 将错误向上抛出（不得静默当作成功）。未传入可用 model 时，系统 MUST 抛出错误，MUST NOT 使用默认单模或保底列表。

#### Scenario: Invoke with model succeeds
- **WHEN** invoke 收到合法 model 且上游成功
- **THEN** 系统返回该次结果
- **AND** SHALL NOT 尝试任何其它模型

#### Scenario: Invoke with model fails once
- **WHEN** invoke 收到合法 model 且该次上游失败（含 429/5xx/超时）
- **THEN** 系统将该错误向上抛出
- **AND** SHALL NOT 切换到其它 provider 或 name

#### Scenario: Invoke without model fails
- **WHEN** invoke 未收到可用 model（None 或 provider/name 为空）
- **THEN** 系统抛出错误
- **AND** SHALL NOT 读取或尝试 `LLM_FALLBACK_MODELS` 或等价保底配置

### Requirement: Required model on LLM HTTP contracts

intent、care_alert、clinic 与 growth_trajectory 等会调用 LLM 的请求，其 `model` 字段 SHALL 为可选。调用方（Go）MAY 省略。Python MUST NOT 在缺省 model 时回落保底换模列表。缺省时 MUST 接受入站并进入既有业务路径，由 `llm_client` 临时 runtime 完成实际上游选型。有传入时 MAY 写入 state/日志。

#### Scenario: Intent without model proceeds

- **WHEN** intent 分析请求未带 model
- **THEN** 系统 MUST NOT 以 `Field required` / 等价校验失败拒绝
- **AND** MUST NOT 使用保底换模列表完成分类；上游 SHALL 使用临时 runtime

#### Scenario: Care alert without model proceeds

- **WHEN** care_alert 分析请求未带 model
- **THEN** 系统 MUST NOT 因缺 model 校验失败
- **AND** MUST NOT 使用保底换模列表；上游 SHALL 使用临时 runtime

#### Scenario: Intent without model fails clearly
- **WHEN** intent 分析请求未带可用 model
- **THEN** 系统不以保底列表完成分类
- **AND** SHALL 失败或返回明确不可用结果（不得假装分类成功）

#### Scenario: Care alert without model fails clearly
- **WHEN** care_alert 分析请求未带可用 model
- **THEN** 系统不以保底列表完成分析
- **AND** SHALL 失败或返回明确错误


### Requirement: Downstream model resolve tolerates omission

当请求 `model` 为省略或 null 时，路由与 `resolve_model_config`（及等价解析）MUST NOT 抛出「model 必传」类错误；MUST 产出可供图使用的空/占位配置，交由 `llm_client` 临时 runtime。系统 MUST NOT 因此恢复跨 provider/name 的保底换模链。

#### Scenario: resolve_model_config None does not raise required

- **WHEN** `resolve_model_config(None)`（或路由在 `request.model is None` 时构建 llm_model）
- **THEN** MUST NOT 抛出「必传」校验错误
- **AND** 后续 LLM 调用仍 SHALL 走临时 runtime

### Requirement: Omitted request model uses temporary runtime

当 HTTP 请求省略 `model`（或解析结果为 None）并进入 `llm_client.invoke` / `stream` 时，`_require_model_config` MUST 仍返回临时硬编码 runtime，MUST NOT 抛出「未传入可用 model」错误，MUST NOT 读取保底换模列表。系统 SHALL 以 INFO 记录「调用方未传 model」并写出实际 runtime provider 与 name（与既有可观测约定一致）。

#### Scenario: Invoke without request model uses runtime

- **WHEN** 业务在未传 model（None）情况下调用 `llm_client.invoke`
- **THEN** 实际上游 SHALL 使用临时硬编码 runtime
- **AND** MUST NOT 因缺 model 失败于 `_require_model_config`

#### Scenario: Stream without request model uses runtime

- **WHEN** 业务在未传 model（None）情况下调用 `llm_client.stream`
- **THEN** 实际上游 SHALL 使用临时硬编码 runtime


### Requirement: Non-model retries may remain

系统 MAY 保留与换模无关的等待或重试（例如 Redis 并发闸门获取许可时的等待、兄弟仓 HTTP 客户端重试、业务节点在 LLM 失败时使用默认数据结构）。系统 MUST NOT 将「更换 LLM provider/name」实现为重试策略。系统 MUST NOT 在本变更中新增「同一 model 自动再调用 N 次」的 LLM 重试环（除非另行变更明确要求）。

#### Scenario: Gate wait is not model rotation
- **WHEN** Redis 并发闸门暂时无法获取许可并在超时前等待重试
- **THEN** 系统仍针对同一 model 获取许可
- **AND** SHALL NOT 因此切换到其它 LLM 模型
---

### Requirement: LLM JSON 去注释后再解析

系统 SHALL 提供共享工具，将 LLM 返回的类 JSON 文本在 `json.loads` 之前去除注释。系统 MUST 支持去除字符串外的 `//` 行注释与 `/* */` 块注释。系统 MUST NOT 删除 JSON 字符串字面量内部的 `//`、`/*` 或 `#` 字符序列（例如 URL `http://`）。去注释后文本仍无法解析为 JSON 时，系统 MUST 按各调用方既有失败/降级策略处理，MUST NOT 假装解析成功。

#### Scenario: 行注释可解析
- **WHEN** LLM 返回含字符串外 `//` 说明的对象文本，其余为合法 JSON 结构
- **THEN** 共享解析 MUST 成功得到对应对象
- **AND** SHALL NOT 因该行注释单独失败

#### Scenario: 字符串内双斜杠保留
- **WHEN** JSON 某字符串字段值为含 `http://` 的 URL
- **THEN** 去注释后该字段值 MUST 仍含 `http://`
- **AND** 解析 MUST 成功

#### Scenario: 去注释后仍非法则降级
- **WHEN** 去注释后文本仍不是合法 JSON
- **THEN** 解析 MUST 失败并交由调用方降级
- **AND** MUST NOT 返回虚构的成功对象冒充模型结果

### Requirement: 解析前统一清洗管线

共享 LLM JSON 加载入口 SHALL 按顺序：去除首尾空白与 markdown 代码围栏（若有）→ 去注释 → `json.loads`（实现上可先抠顶层对象再 loads）。解析成功后，系统 MAY 将对象再序列化为标准 JSON 仅用于日志或规范化，MUST NOT 把含注释的原文当作已解析结构继续使用。

#### Scenario: 围栏加注释仍可解析
- **WHEN** LLM 返回 \`\`\`json 围栏包裹且对象内有字符串外 `//` 注释
- **THEN** 共享加载 MUST 解析成功

### Requirement: 各 LLM JSON 解析点须接入共享工具

凡对 LLM 模型原文执行 JSON 解析以得到业务结构的路径，系统 SHOULD 使用上述共享工具，MUST NOT 仅依赖提示词「禁止注释」作为唯一防护。至少包括：意图分类结果解析、澄清 LLM JSON 解析、护理留意生成 JSON 解析，以及对 LLM 输出做 `json.loads` 的 shared judge 类节点。

#### Scenario: 意图分类接入
- **WHEN** `classify_intent` 解析分类 LLM 返回内容
- **THEN** 系统 SHALL 经共享去注释管线再 loads
- **AND** 仅含注释障碍的合法结构 MUST 能得到意图字典而非仅因注释落入解析失败闲聊

#### Scenario: 澄清与护理留意接入
- **WHEN** 澄清 LLM 或护理留意生成节点解析模型 JSON
- **THEN** 系统 SHALL 使用同一共享去注释能力（或调用同一入口）
---

### Requirement: Native thinking mode on stream when enabled

stream` is called with `thinking_enabled=True` for provider `deepseek` or `glm` (including alias `zhipu`), the system SHALL enable the provider's native thinking/reasoning mode on that request (for example via `extra_body` thinking enabled). When `thinking_enabled=False`, the system MUST NOT enable native thinking mode for that stream call. Shared cached clients used by `invoke` MUST NOT permanently carry thinking-enabled configuration from a prior stream call.

#### Scenario: Stream enables native thinking for DeepSeek

- **WHEN** a caller invokes `stream` with `thinking_enabled=True` and provider `deepseek`
- **THEN** the outbound request includes the provider thinking-enabled parameter

#### Scenario: Invoke is unaffected by stream thinking cache

- **WHEN** a stream call with thinking enabled completes and a later `invoke` uses the same provider and model
- **THEN** that invoke request MUST NOT include thinking-enabled solely due to client cache reuse

### Requirement: Map reasoning_content to LLMResponse.thinking

During streaming with `thinking_enabled=True`, the system SHALL map provider reasoning deltas (including `reasoning_content` or equivalent exposed on the chunk) to `LLMResponse.thinking`, and map answer text deltas to `LLMResponse.content`. A single chunk MAY yield both non-empty `thinking` and non-empty `content`. The system MUST NOT rely on parsing `[思考]` or `思考：` markers inside `content` as the primary mechanism for filling `thinking`.

#### Scenario: Reasoning delta becomes thinking

- **WHEN** a stream chunk contains non-empty reasoning content and empty or absent answer content
- **THEN** the yielded `LLMResponse` has `thinking` equal to that reasoning text and `content` empty (or empty string)

#### Scenario: Answer delta becomes content

- **WHEN** a stream chunk contains non-empty answer content and no reasoning
- **THEN** the yielded `LLMResponse` has `content` equal to that answer text and `thinking` empty

#### Scenario: Mixed chunk

- **WHEN** a stream chunk contains both reasoning and answer content
- **THEN** both fields are populated on the yielded `LLMResponse` without dropping either side

### Requirement: Orchestration thinking ends with newline

Orchestration-stage thinking captions (including `emit_thinking` custom events and route-level captions such as `llm_start`) SHALL end with a trailing newline character. If the source message is non-empty and does not already end with `\n`, the system MUST append `\n` before emitting.

#### Scenario: emit_thinking appends newline

- **WHEN** `emit_thinking` is called with content `"正在翻翻记录…"` (no trailing newline)
- **THEN** the custom stream payload `content` is `"正在翻翻记录…\n"`

#### Scenario: Already terminated caption unchanged

- **WHEN** `emit_thinking` is called with content that already ends with `\n`
- **THEN** the system MUST NOT append an additional `\n`

### Requirement: LLM thinking does not append trailing newline

LLM streaming thinking increments forwarded from `LLMResponse.thinking` to SSE MUST NOT receive a trailing `\r` or `\n` solely for item-delimiter formatting. Leading `\r` is allowed only for the first non-empty thinking increment as required by "Thinking segment starts with carriage return".

#### Scenario: LLM thinking increment without forced trailing delimiter

- **WHEN** a stream chunk yields `thinking="先看夜里喂养"` as a non-first increment (or after leading `\r` has already been applied for the first increment)
- **THEN** the system MUST NOT append a trailing `\r` or `\n` for delimiter purposes

### Requirement: Thinking segment starts with carriage return

Orchestration-stage thinking captions (including `emit_thinking` custom events and route-level captions such as `llm_start`) SHALL begin with a leading carriage return character (`\r`). If the source message is non-empty and does not already start with `\r`, the system MUST prepend `\r` before emitting. Additionally, when clinic or tip SSE forwards LLM streaming thinking increments, the **first** non-empty `thinking` increment in that stream MUST likewise begin with `\r`.

#### Scenario: emit_thinking prepends carriage return

- **WHEN** `emit_thinking` is called with content `"正在翻翻记录…"` (no leading `\r`)
- **THEN** the custom stream payload `content` is `"\r正在翻翻记录…"`

#### Scenario: Already CR-prefixed caption unchanged

- **WHEN** `emit_thinking` is called with content that already starts with `\r`
- **THEN** the system MUST NOT prepend an additional `\r`

#### Scenario: First LLM thinking increment opens a segment

- **WHEN** the first non-empty LLM thinking increment in a clinic or tip stream is `"先看夜里喂养"` (no leading `\r`)
- **THEN** the SSE thinking `content` is `"\r先看夜里喂养"`

#### Scenario: Later LLM thinking increments unchanged

- **WHEN** a later LLM thinking increment in the same stream is `"再补一句"` (no leading `\r`)
- **THEN** the SSE thinking `content` is exactly `"再补一句"` without an added leading `\r`

### Requirement: All LLM calls on outbound SSE paths stream native reasoning

当请求走对外 SSE 入口（clinic `/v1/clinic/stream`、intent `/v1/analyze/intent/stream`、care-alert `/v1/care-alert/analyze/stream`、growth-trajectory turn）时，该请求处理链上每一次 LLM 调用（含主回答、意图分类、needs_history / data_requirement 等判定节点、pending 澄清等）SHALL 使用 `llm_client.stream` 且 `thinking_enabled=True`，并将提供商 reasoning 增量映射为 SSE `type=thinking` 内容透出。SHALL NOT 在上述 SSE 路径上对这类 LLM 调用使用 `invoke` 黑盒后再伪造 thinking。同步非 SSE 接口（如 `/v1/clinic`、`/v1/analyze/intent`）MAY 继续使用 `invoke`。

#### Scenario: Clinic gate LLM reasoning visible

- **WHEN** 客户端调用 `/v1/clinic/stream` 且执行 `judge_needs_history`（或 `judge_data_requirement`）并产生非空 reasoning
- **THEN** 客户端 SHALL 在该节点返回最终状态更新之前收到对应的 `type=thinking` 增量（模型 reasoning），而不仅是编排字幕

#### Scenario: Intent classify LLM reasoning visible

- **WHEN** 客户端调用 `/v1/analyze/intent/stream` 冷启动路径执行 `classify_intent` 并产生非空 reasoning
- **THEN** 客户端 SHALL 收到 `type=thinking` 的 reasoning 增量，SHALL NOT 仅在分类完成后才出现与模型思考相关的可见进度

#### Scenario: Sync non-SSE may invoke

- **WHEN** 客户端调用非流式 `/v1/analyze/intent` 或 `/v1/clinic`
- **THEN** 系统 MAY 对判定/分类/回答使用 `invoke`，且不要求推送 SSE thinking

### Requirement: Multiple reasoning segments per SSE request are allowed

单次对外 SSE 请求中，系统 MAY 推送多段模型 reasoning（例如 clinic：门禁 reasoning 与主回答 reasoning 分属不同段落）。编排字幕与 LLM reasoning 仍共用 `type=thinking`；段首 `\r` 开泡约定（编排字幕与本段首次 LLM thinking 增量）SHALL 继续适用；后续同段 LLM thinking 增量 MUST NOT 再强制加 `\r`。

#### Scenario: Clinic multi-segment thinking

- **WHEN** `/v1/clinic/stream` 先后执行门禁 LLM 与主回答 LLM，且两段均有 reasoning
- **THEN** 客户端 SHALL 能观察到至少两段可区分的 thinking 内容（经由段首 `\r` 或编排字幕分隔），且回答仍以 `type=answer` 推送

### Requirement: No LLM short-circuit paths do not invent reasoning

无 LLM 的短路（如意图缓存命中、精确父名消歧、模板 `speak_history`）SHALL NOT 伪造模型 reasoning；MAY 仅推送编排字幕（若该路径有节点 thinking）。

#### Scenario: Cache hit without classify reasoning

- **WHEN** `/v1/analyze/intent/stream` 命中意图缓存且不执行 `classify_intent`
- **THEN** 系统 SHALL NOT 为分类节点伪造 reasoning 增量；MAY 仍推送缓存/槽位等编排字幕后返回 answer

### Requirement: LLM 思考允许句级下一句首回车

在保留编排字幕段首 `\r` 与「本流/本段首次 LLM thinking 增量可段首 `\r`」既有约定的前提下，系统 MAY 且在实现本仓库句界策略时 SHALL 在「上一句已于句界结束之后的下一句开头」对 LLM thinking 增量前置 `\r`。系统 MUST NOT 将「后续 LLM thinking 增量一律禁止 `\r`」理解为禁止该句级下一句首标记。系统 MUST NOT 在句界字符后仅为分隔而追加 `\r`。

#### Scenario: 句级标记与首包开泡可并存
- **WHEN** 同一 SSE 请求中编排字幕已段首 `\r`，且 LLM reasoning 含两句以上
- **THEN** 第二句及以后各句开头 MAY/SHALL（按句界策略）带 `\r`
- **AND** 编排字幕行为 MUST 保持段首 `\r` 不变

#### Scenario: 非句界增量不加回车
- **WHEN** 某一 LLM thinking 增量位于同一句中间（上一输出未停在句界）
- **THEN** 系统 MUST NOT 仅为分隔而对该增量强制前置 `\r`
---

### Requirement: Accept zhipu as alias for glm

系统 SHALL 将 LLM provider 值 `zhipu` 与 `glm` 视为同一智谱提供商，并使用既有的 `glm_api_key` 与 `glm_base_url` 创建客户端。

#### Scenario: Provider zhipu succeeds
- **WHEN** 调用方传入 `model.provider` 为 `zhipu` 且 GLM API Key 已配置
- **THEN** 系统 SHALL NOT 因提供商名称抛出「不支持的 LLM 提供商」错误，并 SHALL 使用智谱 Base URL 发起调用

#### Scenario: Provider glm still works
- **WHEN** 调用方传入 `model.provider` 为 `glm` 且 GLM API Key 已配置
- **THEN** 系统行为与变更前一致，使用智谱配置发起调用

### Requirement: Provider name normalization

系统在选择 LLM 客户端前 SHALL 对 provider 字符串做去空白与小写规范化；`Zhipu`、`ZHIPU`、`zhipu` SHALL 等价于智谱路径。

#### Scenario: Mixed-case zhipu
- **WHEN** 调用方传入 `provider` 为 `Zhipu`
- **THEN** 系统按智谱提供商处理，不抛出不支持错误

### Requirement: Shared client cache for aliases

对同一模型名，经规范化后同属智谱的 `zhipu` 与 `glm` SHALL 共享同一客户端缓存条目。

#### Scenario: Alias hits same cache
- **WHEN** 先以 `provider=zhipu` 创建某模型客户端，再以 `provider=glm` 请求同一模型名
- **THEN** 系统复用已缓存的客户端实例（逻辑等价于同一 cache key）

### Requirement: Unknown providers still rejected

系统对既非 `deepseek`、亦非智谱别名（`glm`/`zhipu`）、亦非 `siliconflow`、亦非 `modelscope` 的 provider SHALL 拒绝并报错。

#### Scenario: Unsupported provider
- **WHEN** 调用方传入 `provider` 为未知值（例如 `foo`）
- **THEN** 系统抛出表示不支持该提供商的错误

#### Scenario: Known free fallback providers accepted
- **WHEN** 调用方传入 `provider` 为 `siliconflow` 或 `modelscope` 且对应 API Key 已配置
- **THEN** 系统不因「未知提供商」拒绝该请求

### Requirement: Accept siliconflow provider

系统 SHALL 将 LLM provider 值 `siliconflow`（规范化后）识别为硅基流动，并使用 `siliconflow_api_key` 与 `siliconflow_base_url`（缺省国内官方 OpenAI 兼容地址）创建客户端。

#### Scenario: Provider siliconflow with key
- **WHEN** 调用方或保底链使用 `provider=siliconflow` 且 SiliconFlow API Key 已配置
- **THEN** 系统 SHALL NOT 因提供商名称拒绝，并 SHALL 使用硅基流动 Base URL 发起调用

### Requirement: Accept modelscope provider

系统 SHALL 将 LLM provider 值 `modelscope`（规范化后）识别为魔搭 ModelScope，并使用 `modelscope_api_key` 与 `modelscope_base_url`（缺省国内 OpenAI 兼容推理地址）创建客户端。

#### Scenario: Provider modelscope with key
- **WHEN** 调用方或保底链使用 `provider=modelscope` 且 ModelScope API Key 已配置
- **THEN** 系统 SHALL NOT 因提供商名称拒绝，并 SHALL 使用魔搭 Base URL 发起调用
---

### Requirement: Temporary hardcoded runtime model in llm_client

在产品验证临时阶段，`LLMClient` 的 `_require_model_config` SHALL 返回常量硬编码的唯一 runtime 模型配置：`provider=deepseek`、`name=deepseek-v4-flash`、`max_in_flight=50`。`invoke` 与 `stream` SHALL 使用该配置发起上游调用。系统 MUST NOT 从环境变量或 settings 读取该临时型号。系统 MUST NOT 因此恢复跨 provider/name 的 fallback 换模链。

#### Scenario: invoke uses hardcoded model regardless of caller input
- **WHEN** 业务代码调用 `llm_client.invoke`，并传入与硬编码不同的 `LLMModelConfig`（例如 `provider=siliconflow`）
- **THEN** 实际上游调用 SHALL 使用 `deepseek` / `deepseek-v4-flash`，且 SHALL NOT 使用调用方传入的 provider/name

#### Scenario: stream uses hardcoded model regardless of caller input
- **WHEN** 业务代码调用 `llm_client.stream`，并传入任意合法 `LLMModelConfig`
- **THEN** 实际上游调用 SHALL 使用 `deepseek` / `deepseek-v4-flash`

#### Scenario: No env-based runtime model selection
- **WHEN** 部署环境未配置任何 `LLM_RUNTIME_*`（或等价）环境变量
- **THEN** 临时 runtime 模型选型仍 SHALL 生效（因常量硬编码于代码）

### Requirement: Observability when ignoring Go-passed model

当调用方传入的 model 的 `provider` 或 `name` 与硬编码 runtime 不一致时，系统 SHALL 以 INFO 级别记录一条日志，明确说明忽略了调用方/Go 传入的 model，并写出实际使用的 runtime provider 与 name。

#### Scenario: Log on override
- **WHEN** 传入 `provider=glm` 且硬编码为 `deepseek`/`deepseek-v4-flash`
- **THEN** 日志中 SHALL 出现可识别的「忽略」语义，并包含实际 runtime 的 provider 与 name

### Requirement: No duplicate route-level model hardcodes

意图、护理留意、成长轨迹、陪伴等 HTTP 路由 MUST NOT 再各自硬编码替换 `request.model`（或等价）作为临时选型手段；临时选型的唯一权威点 SHALL 为 `llm_client._require_model_config`。路由仍可将请求中的 `model` 写入 state/日志，但其值对实际上游选型无约束力。

#### Scenario: Route does not independently force a different model
- **WHEN** 客户端调用任意依赖 `llm_client` 的业务接口，且请求 body 含任意合法 `model`
- **THEN** 实际上游选型 SHALL 仅由 `llm_client` 硬编码决定，不得再出现路由层另一套写死型号覆盖链
---

### Requirement: LLM 思考按句在下一句首加回车

当系统向外透出 LLM 原生 reasoning 流式增量时，系统 SHALL 检测句界字符（中文 `。！？` 与英文 `.!?`）。当上一句已在句界处结束后，系统 SHALL 在**下一句**输出内容的开头前置一个 `\r`。系统 MUST NOT 在句界字符之后直接拼接 `\r`（以免流结束时客户端清空最后一句字幕）。系统 MUST NOT 对每个 token/增量一律加 `\r`。

#### Scenario: 第二句开头带回车
- **WHEN** reasoning 先后产出「先判断是否预测。」与「再对齐事件名」
- **THEN** 含「再对齐」的那次透出内容 SHALL 以 `\r` 开头（或该句正文前紧接 `\r`）
- **AND** 「。」之后 MUST NOT 单独或紧随发出仅用于清空的 `\r`

#### Scenario: 流结束不发裸回车
- **WHEN** reasoning 以句界字符结束且之后无更多正文
- **THEN** 系统 MUST NOT 再发送仅含 `\r` 或句末后多余 `\r` 的 thinking 事件导致字幕被清空

### Requirement: 覆盖全部 agent 的 LLM 思考出口

feeding intent、clinic、care-alert、growth-trajectory 等对外 SSE 路径上，凡将 LLM reasoning 映射为 `type=thinking` 的流式出口，SHALL 应用同一套句界「下一句首 `\r`」处理。编排节点字幕（非 LLM reasoning）不在本要求强制改写范围内。

#### Scenario: 共用出口一致
- **WHEN** intent 图内维 LLM 与 clinic 主答 LLM 均产生多句 reasoning
- **THEN** 两处 SHALL 均在上一句结束后的下一句开头前置 `\r`
---

### Requirement: Yield thinking before executing each preparation step

对于 clinic、tip 以及 intent 冷启动流式路径中的每个数据准备（或意图）节点，系统 SHALL 先通过 SSE 发送对应的 thinking 事件，再执行该节点逻辑。

#### Scenario: Clinic step order
- **WHEN** 客户端调用 `/v1/clinic/stream` 且进入数据准备阶段
- **THEN** 对每一个将执行的准备节点，thinking 事件的发送时刻 SHALL 早于该节点逻辑开始执行

#### Scenario: Tip step order
- **WHEN** 客户端调用 `/v1/tip/stream` 且进入数据准备阶段
- **THEN** 对每一个将执行的准备节点，thinking 事件的发送时刻 SHALL 早于该节点逻辑开始执行

#### Scenario: Intent stream step order
- **WHEN** 客户端调用 `/v1/analyze/intent/stream` 且走冷启动图路径
- **THEN** 对每一个将执行的意图/数据节点，thinking 事件的发送时刻 SHALL 早于该节点逻辑开始执行

### Requirement: Do not rely on post-completion updates for step thinking

流式路径 SHALL NOT 仅以 LangGraph `astream(stream_mode="updates")` 的节点完成事件作为「当前步 thinking」的唯一触发方式（该方式天然在执行之后）。

#### Scenario: Stream path uses explicit pre-step emission
- **WHEN** 实现 clinic/tip/intent 流式数据准备推进
- **THEN** 实现 SHALL 在调用节点函数之前发出该步 thinking（显式步进或等价机制）

### Requirement: Clinic implicit feedback announces before running

当 clinic 流式请求需要执行隐式建议采纳判定时，系统 SHALL 先发送 thinking，再执行判定逻辑。

#### Scenario: Feedback judge is announced
- **WHEN** 会话存在未处理的 last_suggestion 且将运行隐式判定
- **THEN** 客户端先收到相关 thinking，再进入判定耗时逻辑

### Requirement: Conditional intent routing preserved

intent 流式步进 SHALL 保持与现有意图图一致的分支语义（向量后路由、分类后路由至 history / clinic agent / end 等）。

#### Scenario: Feeding path still ends without clinic prep chain
- **WHEN** 冷启动意图分类结果为 feeding（或向量高置信直接结束路径）
- **THEN** 流式步进 SHALL NOT 错误地强制跑完 history/clinic 全链

### Requirement: SSE event shape unchanged

本能力 SHALL NOT 改变既有 SSE 事件类型字段约定（如 thinking / answer / done 及 intent answer JSON 包装方式）。

#### Scenario: Clients keep parsing same event types
- **WHEN** 升级后客户端仍按原 type 字段解析流
- **THEN** 事件仍可被识别为 thinking 或 answer（或 done），无需新必填字段
---

### Requirement: Progressive thinking excludes tip

渐进/编排 thinking 约定适用于存活图（clinic、intent、care-alert、growth-trajectory 等）。系统 MUST NOT 再要求 tip 数据准备阶段的逐步 thinking。

#### Scenario: Tip thinking not required

- **WHEN** tip 模块已删除
- **THEN** 规格 MUST NOT 强制 `/v1/tip/stream` 的逐步 thinking 行为

### Requirement: Orchestration caption then LLM reasoning for LLM nodes

对于对外 SSE 路径上含 LLM 调用的编排节点，系统 SHALL 先推送该节点的编排字幕（`emit_thinking` 或等价），再在 LLM 流式过程中推送模型 reasoning 增量。编排字幕与 reasoning 增量均使用 `type=thinking`，但语义上字幕表示「节点开始」，reasoning 表示「模型思考」。SHALL NOT 仅以编排字幕替代模型 reasoning。

#### Scenario: Caption precedes classify reasoning

- **WHEN** intent 流式执行 `classify_intent`
- **THEN** 客户端 SHALL 先收到该节点编排字幕类 thinking，再（若模型有 reasoning）收到 reasoning 增量

#### Scenario: Caption precedes clinic gate reasoning

- **WHEN** clinic 流式执行 `judge_needs_history` 且调用 LLM
- **THEN** 客户端 SHALL 先收到门禁节点编排字幕，再收到该次 LLM 的 reasoning 增量（若有）
---

### Requirement: Progressive thinking invokes sync and async nodes safely

`run_one_step_with_thinking` 与 `run_linear_steps_with_thinking` 在 yield thinking 之后执行节点时，SHALL 支持同步节点（直接返回 patch dict）与异步节点（返回 awaitable，再解析为 patch）。SHALL NOT 对同步返回的 dict 使用无效的 `await` 导致 TypeError。

#### Scenario: Sync match node on intent stream

- **WHEN** intent 流式步进调用同步的 `match_event_by_vector`
- **THEN** 步进助手 SHALL 成功取得 patch 并合并进 state，且不抛出 `TypeError: object dict can't be used in 'await' expression`

#### Scenario: Async node still awaited

- **WHEN** 步进助手调用 async 节点（如 `classify_intent`）
- **THEN** 系统 SHALL await 该协程并将返回的 dict 合并进 state

### Requirement: Thinking-before-execute order unchanged

兼容 sync/async 后，系统 SHALL 仍先向调用方 yield thinking 文案，再执行节点函数。

#### Scenario: Thinking precedes sync node work

- **WHEN** 对同步节点执行一步步进
- **THEN** 消费者先收到 `(node_name, thinking_text)`，之后节点才运行并更新 state
---
---

### Requirement: LLM thinking display MUST strip Latin letters and format marks

系统经共用思考管道向客户端推送的 LLM reasoning 增量 MUST 去掉拉丁字母（`A–Z`、`a–z`）以及常见 JSON / markdown 格式符号。MUST NOT 要求过滤后的文案仍完整通顺。回答正文与图节点固定编排字幕 MUST NOT 经此剔除。

#### Scenario: English field names disappear from thinking SSE

- **WHEN** 模型思考增量中含有拉丁字母字段名或 JSON / markdown 标记
- **THEN** 对外 thinking 事件的 content MUST 不含这些拉丁字母与格式符号
- **AND** 其中的中文与数字 MAY 保留

#### Scenario: Answer body stays unchanged

- **WHEN** 同一次 LLM 调用既产出 reasoning 又产出回答正文
- **THEN** 回答正文 MUST 仍按模型原文聚合，MUST NOT 被思考字幕剔除规则改写

#### Scenario: Shared pipeline covers all collectors

- **WHEN** 任意模块经 `stream_llm_collect` 透出 LLM 思考
- **THEN** 该思考增量 MUST 经过同一套剔除
- **AND** MUST NOT 要求各智能体单独再过滤一次

#### Scenario: Empty after strip is not emitted

- **WHEN** 一段思考增量剔除后为空或仅空白
- **THEN** 系统 MUST NOT 为此推送一条空的 thinking 事件
---

### Requirement: 思考字幕去掉英文标点

系统经 `ThinkingSentenceCrRewriter` 向客户端推送的 LLM reasoning 增量 MUST 去掉英文标点。MUST 去掉的字符至少包括 `,` `.` `(` `)` `>`，以及 `-` `<` `;` `/` `\` `|` `=` `+` `~` `@` `%` `^` `&` `!` `?`。剔除后仅剩空白的增量 MUST NOT 推送。中文、数字、空白、段首 `\r`、中文句界（`。！？`）与中文标点 MUST 保留。回答正文与图节点固定编排字幕 MUST NOT 经此剔除。

#### Scenario: 英文思考削掉字母后不再剩标点

- **WHEN** 模型思考增量为 `(event_id) -> next, done.`
- **THEN** 对外 thinking 事件的 content MUST NOT 含有 `,` `.` `(` `)` `>` `-` 或拉丁字母
- **THEN** 该增量在字母与上述英文标点都去掉后若已无可见字符，MUST NOT 推送 thinking 事件

#### Scenario: 中文思考保留句界与中文标点

- **WHEN** 模型思考增量含有中文、中文逗号与中文句号，例如 `看一下，配方奶。`
- **THEN** 对外 thinking 的 content MUST 保留这些汉字、`，` 与 `。`
- **THEN** 句号结束之后的下一句 MUST 仍可在段首带 `\r`

#### Scenario: 回答正文不改写

- **WHEN** 同一轮 LLM 的回答正文含有英文标点或括号
- **THEN** 回答 content MUST 按模型原文聚合，MUST NOT 被思考字幕剔除规则改写
---
