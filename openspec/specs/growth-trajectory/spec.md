# growth-trajectory

## Purpose

成长轨迹有序变更、提示词与成长建议输出的行为规格。 Growth-trajectory turn APIs and prompt ownership.

<!-- migrated-from: growth-suggestion, growth-trajectory-ordered-changes, growth-trajectory-prompts -->

## Requirements

### Requirement: 成长建议接口

系统 SHALL 通过 clinic 陪伴接口（`POST /v1/clinic` 或 `/v1/clinic/stream`）支持成长建议场景，SHALL NOT 再要求意图分析接口以 `target_type=suggest` 走内部 clinic agent 后处理。

#### Scenario: 经 clinic 生成喂养建议
- **WHEN** 调用方对 `/v1/clinic` 发送「宝宝最近食量怎么样」
- **THEN** 系统根据 clinic 数据准备（含历史）生成陪伴/建议文本于 `answer`

#### Scenario: 意图入口不再产出 suggest 结构
- **WHEN** 用户对 `/v1/analyze/intent` 发送同类问题
- **THEN** 系统 SHALL NOT 返回依赖 Go 再调建议链路的 `target_type=suggest` 空 content 结构作为主路径
- **AND** SHALL 按意图图规则给出 conversation 或查记录结果，完整建议由调用方改打 clinic

### Requirement: 历史数据聚合

系统 SHALL 在 clinic 路径根据用户问题使用已拉取的历史数据（含统计口径由生成模型完成），不得为此在意图图恢复 suggest 专用聚合节点。

#### Scenario: 日均喂养量类问题走 clinic
- **WHEN** 用户经 clinic 询问「最近一周宝宝平均每天吃多少」
- **THEN** 回答 SHALL 基于注入的历史，无史时明确不足

### Requirement: LLM 建议生成

系统 SHALL 在 clinic 生成中使用 LLM 结合历史与画像给出自然语言建议；意图路径 MUST NOT 再调用 clinic_answer。

#### Scenario: clinic 生成详细建议
- **WHEN** clinic_graph 完成数据准备并生成
- **THEN** `answer` 为自然语言建议或陪伴说明
---

### Requirement: Trajectory Markdown prioritizes ordered possible changes

成长轨迹最终 Markdown SHALL 以「未来 horizon 日内可能发生的变化」为主段，用有序编号列出可观察的可能变化（发展先后或可能性从高到低）。主段 MUST NOT 使用「第1天」「第2天」等日历日作为主要分节。注意事项与喂养相关段落 MAY 保留但 MUST NOT 喧宾夺主。面向家长的正文篇幅 SHALL 以约 400～600 字为导向（替换约 200 字硬顶）。

#### Scenario: Numbered ladder not calendar days

- **WHEN** generate 产出未来 7 天轨迹 Markdown
- **THEN** 主段包含至少 2 条有序编号的可能变化
- **AND** MUST NOT 以「第1天」「第2天」…作为主要分节标题或主结构

#### Scenario: Length guidance relaxed

- **WHEN** 读取成长轨迹 system 或 generate user 提示
- **THEN** 字数约束 SHALL 体现约 400～600 字量级
- **AND** MUST NOT 再以约 200 字作为唯一硬顶

### Requirement: Plan questions probe ability boundaries with free_text when needed

`plan_next` 的决策提示 SHALL 要求：在信息不清时优先补问当前能力边界与近期行为细节，以便支撑有序可能变化。`format=choice` 时 choices MUST 仍恰好 2 个中文选项；需要细挖时 SHALL 使用 `format=free_text`。

#### Scenario: Fine detail uses free_text

- **WHEN** plan 决定 ask 且需要家长描述具体能力（如扶站是否稳定）
- **THEN** 待问 MAY 为 free_text
- **AND** 若为 choice 则 choices 长度 MUST 为 2

### Requirement: Final free_text is mandatory before generate

成长轨迹在调用 generate 产出 Markdown 之前，SHALL 至少完成一次 `final_free_text`（家长自述兜底）。当 plan 判定信息已够（enough）但尚未完成末问时，系统 MUST 先进入 final free_text，MUST NOT 直接 generate。

#### Scenario: Early enough still asks final free_text

- **WHEN** structured 问答未满最大轮次且 plan 输出 enough，且 final_ask_done 为 false
- **THEN** 下一步 SHALL 为 final_free_text（或等价 final_ask 路由）
- **AND** MUST NOT 立即进入 generate

#### Scenario: After final free_text generate runs

- **WHEN** final_free_text 完成且 final_ask_done 为 true
- **THEN** 图 SHALL 进入 generate
---

### Requirement: Growth trajectory system prompt requires Chinese internal thinking

成长轨迹共用 system 提示（`GROWTH_TRAJECTORY_SYSTEM_PROMPT`）SHALL 明确要求模型在内部思考 / 提供商 reasoning 通道中使用中文。该约束 MUST 出现在 system 正文中，且 MUST 应用于所有使用该 system 的成长轨迹 LLM 调用（含 confirm、plan、ask 兜底、generate）。系统 MUST NOT 仅依赖 user message 来约束思考语言。

#### Scenario: System prompt text includes Chinese-thinking constraint

- **WHEN** 读取成长轨迹 system 提示常量
- **THEN** 正文中 SHALL 包含要求内部思考（reasoning）使用中文的明确约束

#### Scenario: Confirm / plan / generate share the same system

- **WHEN** `confirm_prior`、`plan_next`（含 ask 兜底）或 `generate` 发起 LLM 调用
- **THEN** 调用 SHALL 使用含「内部思考用中文」约束的同一成长轨迹 system 提示

### Requirement: Answer schema language constraints remain

在新增思考语言约束后，成长轨迹 system / 各阶段 user 提示对最终输出的既有语言与 schema 要求 SHALL 保持有效：结构化字段中面向家长的文案与选项仍须为中文（或按既有 schema 约定），Markdown 轨迹仍面向中文家长阅读。新增思考语言约束 MUST NOT 取消这些最终输出约束。

#### Scenario: Final output still Chinese-oriented

- **WHEN** plan / confirm / ask 要求 JSON，或 generate 要求 Markdown
- **THEN** 既有「中文理由 / 中文选项 / 家长可读 Markdown」类规则 SHALL 仍存在于对应提示词中
---
