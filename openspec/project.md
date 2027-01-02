# 项目上下文

本文件是仓库 **唯一** AI / OpenSpec 项目入口（Cursor 规则与 `openspec/config.yaml` 均指向此处）。**不再维护** 根目录 `AGENTS.md`。行为级 MUST 以 `openspec/specs/<domain>/spec.md` 为准；下文只提供名片、布局与短指针。

## 项目目标

`python_ai_talk` 是胖宝智能内核（FastAPI + LangGraph），被 `go_ai_talk` 调用。覆盖喂养意图、历史、clinic、护理留意点、成长轨迹、陪伴与预测等能力；不独立对外 C 端。

## 技术栈

- Python 3.12 / FastAPI / LangGraph
- Chroma（BGE-small-zh-v1.5）、httpx 调兄弟仓、cachetools TTL
- LLM：DeepSeek / Zhipu
- OpenSpec CLI 2.1.x（`spec-driven`：proposal → specs → design → tasks）

## OpenSpec 布局

- **真相**：`openspec/specs/<domain>/spec.md`（十四域，见下）。**禁止**再维护 `openspec/specs/v*.md` 巨石或 `scripts/sync_specs_to_version.py`。
- **变更**：`openspec/changes/<change-id>/`；delta 位于 `changes/<id>/specs/<domain>/spec.md`。
- **归档**：合并 delta 进主规格（若实现阶段已写妥主规格可 `--skip-specs`），然后 **删除**该 change 目录；默认 **不保留** `openspec/changes/archive/`。
- **制品语言**：简体中文；每条 `### Requirement` 须含英文 **SHALL** 或 **MUST**。
- 细则见各域规格与下文工程指针。

### 十四域

| 域 | 摘要 |
|---|---|
| `runtime-platform` | Docker/CI、健康检查、Chroma/Redis、环境与部署 |
| `llm-runtime` | LLM 调用链、流式 thinking、模型覆盖与兜底 |
| `shared-graph` | 跨模块 LangGraph 共享节点与图状态 |
| `observability` | 访问日志过滤、422 与可观测约定 |
| `protocol-contracts` | HTTP/Go 解包、请求别名与字段契约 |
| `feeding-intent` | 喂养意图识别、切段、CRUD 与会话连续 |
| `feeding-history` | 历史查询、筛选与日汇总播报 |
| `feeding-flywheel` | 意图缓存飞轮、向量、cue/词典 |
| `prediction` | 预测问答、算法兜底与 prediction 服务 |
| `clinic` | 喂养建议咨询、流式与反馈 |
| `care-alert` | 护理留意点分析与提示 |
| `companion` | 陪伴/闺蜜人设与会话预算 |
| `growth-trajectory` | 成长轨迹提示与有序变更 |
| `agent-miss` | 漏答收件箱与 miss 对外话术 |

## 工程约束指针

实现代码前对照对应域规格（勿在本文件重复长文 MUST）：

- system 提示词落在各模块 `prompts/system.py`；禁止恢复 tip / 外置 prompt 飞轮 → 见 `clinic` / `care-alert` / `llm-runtime`
- 对外 SSE 真流式；喂养意图链路 `thinking_enabled=False` → `llm-runtime` / `feeding-intent`
- 不生成、不改动测试文件 → 变更 tasks 不得写测试任务
- 验证过程不自启动项目；交给用户手动启动验收 → 见 `.cursor/rules/no-auto-start-verify.mdc`
- 业务逻辑中文注释；按 `feeding` / `clinic` / `care_alert` / `growth_trajectory` / `shared` 分目录
- 禁止跨业务模块直接导入；共享放 `shared`

## 重要约束（评审检查项）

- 行为变更是否落到某域 `### Requirement` / `#### Scenario`，禁止规格悬空。
- 是否误用已删除的 `v*.md` 巨石或 `sync_specs_to_version.py`。
- 归档是否合并（或 skip-specs）并删除 change，而非堆 `changes/archive/`。
- 意图 miss 对外话术 / 预测合并 / 双服务镜像 tag 等是否对照对应域与活跃 change。
- 默认实现 / apply 是否未自启动项目做验证；代码完成后是否交给用户手动启动验收。
