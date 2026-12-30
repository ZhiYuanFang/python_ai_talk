# runtime-platform

## Purpose

Python 服务运行时、Docker/CI、健康检查、Chroma/Redis 部署与环境配置的行为规格。 Covers process bootstrap, packaging, and infra gateways.

<!-- migrated-from: chromadb-api-compatibility, cicd-pipeline, code-organization-standard, dead-code-cleanup, dead-suggest-path-removal, deploy-guide, docker-deployment, docker-image-optimization, embedding-model-packaging, env-config, healthcheck-path-fix, lazy-singleton-init, python-runtime, redis-gate-cluster-fix, redis-gate-clusternode, redis-gate-eval-api, silence-chroma-telemetry, vector-db-build, vector-db-guide -->

## Requirements

### Requirement: ChromaDB API 兼容性

向量存储模块 SHALL 同时兼容 ChromaDB 0.4.x 和 0.5.x+ 版本的 API，在调用 `query()` 和 `get()` 方法时，`include` 参数中 SHALL NOT 包含 `"ids"` 选项。

#### Scenario: 在 ChromaDB 0.5.x+ 下执行向量检索
- **WHEN** 调用 `vector_store.search()` 执行相似性检索
- **THEN** `collection.query()` 的 `include` 参数不包含 `"ids"`
- **AND** 检索正常返回结果，包含 `ids`、`documents`、`metadatas`、`distances`

#### Scenario: 在 ChromaDB 0.5.x+ 下获取文档
- **WHEN** 调用 `vector_store.get_documents_by_doc_id()` 或 `vector_store.get_all_documents()` 获取文档
- **THEN** `collection.get()` 的 `include` 参数不包含 `"ids"`
- **AND** 查询正常返回结果，包含 `ids`、`documents`、`metadatas`

#### Scenario: 在 ChromaDB 0.5.x+ 下清理低质量知识
- **WHEN** 调用 `vector_store.cleanup_low_quality_knowledge()` 清理低质量知识
- **THEN** `collection.get()` 的 `include` 参数不包含 `"ids"`
- **AND** 查询正常返回结果，可正确筛选并删除低质量文档

#### Scenario: 在 ChromaDB 0.5.x+ 下补全元数据
- **WHEN** 调用 `vector_store.ensure_metadata_completeness()` 补全元数据
- **THEN** `collection.get()` 的 `include` 参数不包含 `"ids"`
- **AND** 查询正常返回结果，可正确遍历所有文档并补全元数据
---
---

### Requirement: GitHub Actions 工作流

系统 SHALL 提供 `.github/workflows/docker-acr.yml`，支持 tag 触发自动构建推送阿里云 ACR。

#### Scenario: tag 触发构建
- **WHEN** 推送 git tag `v1.0.0-rc.1`
- **THEN** GitHub Actions 自动触发构建工作流

#### Scenario: 环境判断
- **WHEN** tag 为 `v1.0.0-rc.1` 或 `v1.0.0-beta.1`
- **THEN** 工作流判断为测试环境，使用 test 环境的 REGISTRY

#### Scenario: 生产环境判断
- **WHEN** tag 为纯数字版本（如 `v1.0.0`）
- **THEN** 工作流判断为生产环境，使用 prod 环境的 REGISTRY

### Requirement: ACR 登录

系统 SHALL 使用 GitHub Secrets 中的 ACR_USERNAME 和 ACR_PASSWORD 登录阿里云 ACR。

#### Scenario: 登录成功
- **WHEN** 工作流执行登录步骤
- **THEN** 使用 Secrets 中的凭证成功登录 ACR

#### Scenario: 登录失败
- **WHEN** Secrets 凭证错误
- **THEN** 工作流失败并输出错误信息

### Requirement: 镜像构建与推送

系统 SHALL 按构建 matrix 为每个待构建服务构建 Docker 镜像并推送到阿里云 ACR。每个服务 MUST 使用对应的 Dockerfile（`Dockerfile.python-ai-talk` 或 `Dockerfile.python-prediction`）。每个服务 MUST 推送两个标签：`${REGISTRY}/<service-id>:${primary_tag}` 与 `${REGISTRY}/<service-id>:${GITHUB_SHA}`，其中 `<service-id>` 为 `python-ai-talk` 或 `python-prediction`，`primary_tag` 为去掉 `+` 构建后缀后的 base tag。

#### Scenario: 构建 talk 镜像
- **WHEN** 构建范围包含 `python-ai-talk`
- **THEN** 工作流使用 `Dockerfile.python-ai-talk` 构建并推送 `${REGISTRY}/python-ai-talk:${primary_tag}` 与 `${REGISTRY}/python-ai-talk:${GITHUB_SHA}`

#### Scenario: 构建 prediction 镜像
- **WHEN** 构建范围包含 `python-prediction`
- **THEN** 工作流使用 `Dockerfile.python-prediction` 构建并推送 `${REGISTRY}/python-prediction:${primary_tag}` 与 `${REGISTRY}/python-prediction:${GITHUB_SHA}`

#### Scenario: 构建生产镜像
- **WHEN** 工作流执行构建步骤
- **THEN** 使用 Dockerfile 构建生产镜像

#### Scenario: 推送镜像
- **WHEN** 工作流执行推送步骤
- **THEN** 镜像被推送到 `${REGISTRY}/python-ai-talk:${tag}`

#### Scenario: 多标签推送
- **WHEN** 工作流执行推送步骤
- **THEN** 镜像同时推送到 `${REGISTRY}/python-ai-talk:${tag}` 和 `${REGISTRY}/python-ai-talk:${tag}-<sha>`


### Requirement: 手动触发

系统 SHALL 支持通过 `workflow_dispatch` 手动触发构建，并允许指定目标环境、base `image_tag`，以及可选的逗号分隔服务别名列表（留空表示全量）。

#### Scenario: 手动触发全量
- **WHEN** 在 GitHub Actions 页面手动触发且 services 留空
- **THEN** 工作流构建并推送 `python-ai-talk` 与 `python-prediction`

#### Scenario: 手动触发单服务
- **WHEN** 手动触发且 services 填入 `prediction`
- **THEN** 工作流仅构建并推送 `python-prediction`

#### Scenario: 手动触发构建
- **WHEN** 在 GitHub Actions 页面手动触发工作流
- **THEN** 工作流执行构建推送流程


### Requirement: 构建取消

系统 SHALL 在新的推送触发时自动取消之前正在运行的工作流。

#### Scenario: 自动取消旧工作流
- **WHEN** 新的 tag 推送触发工作流，而之前的工作流正在运行
- **THEN** 之前的工作流被自动取消

### Requirement: 构建范围

系统 SHALL 支持与 go_ai_talk 同构的构建范围：git tag 形如 `vMAJOR. 无 `+` 后缀且非手动指定 services 时 MUST 全量构建两服务。 `primary_tag`（ACR 主 tag）MUST 为 `+` 之前的 base tag。 某次构建产出的 `primary_tag` MUST 与**本次被构建服务**在服务器上将要写入的对应 `*_IMAGE_TAG` 对齐，MUST NOT 再要求两服务共用单一 `IMAGE_TAG`。

#### Scenario: 全量 tag 构建
- **WHEN** 推送 git tag `v1.0.0-rc.1`（无 `+` 后缀）
- **THEN** 工作流构建并推送 `python-ai-talk` 与 `python-prediction` 至 test 环境 REGISTRY
- **AND** 镜像主 tag 为 `v1.0.0-rc.1`

#### Scenario: 仅 talk
- **WHEN** 推送 git tag `v1.0.0-rc.1+talk`
- **THEN** 工作流仅构建并推送 `python-ai-talk`
- **AND** 镜像主 tag 为 `v1.0.0-rc.1`
- **AND** 运维可将服务器 `PYTHON_AI_TALK_IMAGE_TAG` 设为 `v1.0.0-rc.1` 而不必改动 `PYTHON_PREDICTION_IMAGE_TAG`

#### Scenario: 仅 prediction
- **WHEN** 推送 git tag `v1.0.0-rc.1+prediction`
- **THEN** 工作流仅构建并推送 `python-prediction`
- **AND** 镜像主 tag 为 `v1.0.0-rc.1`
- **AND** 运维可将服务器 `PYTHON_PREDICTION_IMAGE_TAG` 设为 `v1.0.0-rc.1` 而不必改动 talk 的 tag 变量

#### Scenario: 生产全量
- **WHEN** 推送 git tag `v1.0.0`
- **THEN** 工作流在 prod 环境全量构建并推送两服务

#### Scenario: 单服务构建
- **WHEN** tag 为 `v1.0.0-rc.1+python`
- **THEN** 工作流仅构建 python-ai-talk 服务

#### Scenario: 全量构建
- **WHEN** tag 不包含 `+python`
- **THEN** 工作流跳过构建（仅 Python 仓库触发）


### Requirement: 系统将喂养动作和喂养建议代码分离

系统 SHALL 将喂养动作和喂养建议代码分离到独立文件夹，便于问题追溯和维护。

#### Scenario: 目录结构分离
- **WHEN** 系统重构代码
- **THEN** 创建 `app/feeding/` 目录存放喂养动作代码
- **AND** 创建 `app/clinic/` 目录存放喂养建议代码
- **AND** 创建 `app/shared/` 目录存放共享服务

### Requirement: 系统制定全局代码注释规范

系统 SHALL 制定全局代码注释规范，确保每行关键业务逻辑都有中文注释。

#### Scenario: 文件级注释
- **WHEN** 创建新Python文件
- **THEN** 文件开头必须包含文件级注释
- **AND** 注释包含业务说明、设计思路和使用场景

#### Scenario: 类级注释
- **WHEN** 创建新类
- **THEN** 类定义后必须包含类级注释
- **AND** 注释包含业务说明、设计思路和核心属性

#### Scenario: 方法/函数级注释
- **WHEN** 创建新方法/函数
- **THEN** 方法/函数定义后必须包含详细注释
- **AND** 注释包含业务逻辑、参数说明和返回值说明

#### Scenario: 代码行级注释
- **WHEN** 编写关键业务逻辑代码
- **THEN** 每行关键代码必须有中文注释
- **AND** 注释说明业务逻辑含义

### Requirement: 系统规范代码命名

系统 SHALL 规范代码命名，使用清晰的命名方式。

#### Scenario: 文件命名
- **WHEN** 创建新文件
- **THEN** 使用小写字母和下划线命名
- **AND** 清晰表达文件功能

#### Scenario: 类命名
- **WHEN** 创建新类
- **THEN** 使用PascalCase命名
- **AND** 清晰表达类的职责

#### Scenario: 方法/函数命名
- **WHEN** 创建新方法/函数
- **THEN** 使用snake_case命名
- **AND** 清晰表达功能

#### Scenario: 变量命名
- **WHEN** 定义新变量
- **THEN** 使用snake_case命名
- **AND** 避免缩写，使用完整单词

### Requirement: 系统规范API路由组织

系统 SHALL 按功能模块组织API路由，使用清晰的路径前缀。

#### Scenario: 喂养动作API路由
- **WHEN** 创建喂养动作API路由
- **THEN** 使用 `/v1/feeding/` 作为路径前缀
- **AND** 使用 `feeding` 作为标签

#### Scenario: 喂养建议API路由
- **WHEN** 创建喂养建议API路由
- **THEN** 使用 `/v1/clinic/` 作为路径前缀
- **AND** 使用 `clinic` 作为标签
---
---

### Requirement: 构建脚本 SHALL 使用共享模块的 VectorStore

`scripts/build_vector_db.py` MUST 从 `app.shared.vector_store` 导入 `vector_store` 实例，而非旧版 `app.services.vector_store`。

#### Scenario: 构建脚本使用正确的 VectorStore

- **WHEN** 执行 `python scripts/build_vector_db.py` 构建向量库
- **THEN** 系统 SHALL 使用 `app.shared.vector_store.VectorStore` 实例进行文档 Embedding 和写入
- **AND** 写入的知识文档 SHALL 包含扩展元数据字段（quality_score、match_count、helpful_count、source 等）

### Requirement: 项目 SHALL 不包含死代码

项目 SHALL 不保留已被重构替代的旧代码目录和文件。

#### Scenario: 旧代码目录被删除

- **WHEN** 完成清理后检查项目结构
- **THEN** 以下目录/文件 SHALL 不存在：
  - `app/services/`（已被 `app/shared/` 替代）
  - `app/graphs/`（已被 `app/clinic/graphs/` + `app/feeding/graphs/` 替代）
  - `app/schemas/`（已被 `app/clinic/schemas/` + `app/feeding/schemas/` 替代）
  - `app/clinic/services/knowledge_vector_store.py`（无任何引用的死代码）

#### Scenario: 服务正常启动

- **WHEN** 删除死代码后启动服务
- **THEN** 服务 SHALL 正常启动，无 ImportError 或 ModuleNotFoundError
- **AND** 向量库 SHALL 正常初始化和检索

### Requirement: 文档 SHALL 引用正确的模块路径

`docs/vector_db_guide.md` 中的代码示例 MUST 引用 `app.shared.vector_store`，而非旧版 `app.services.vector_store`。

#### Scenario: 文档示例代码引用正确

- **WHEN** 检查 `docs/vector_db_guide.md` 中的 import 语句
- **THEN** 所有 `from app.services.vector_store` 引用 SHALL 更新为 `from app.shared.vector_store`
---
---

### Requirement: Suggest generation does not use suggest_answer module

系统 SHALL NOT 再通过 `suggest_answer` 提示词模块生成 intent suggest 回答。意图图 SHALL NOT 再路由 `target_type=suggest` 到 clinic agent。成长建议与陪伴长文 SHALL 由 clinic HTTP（`/v1/clinic` 或 `/v1/clinic/stream`）承担。

#### Scenario: suggest_answer module removed
- **WHEN** 代码库完成本变更
- **THEN** 仓库中 SHALL NOT 存在被运行时引用的 `suggest_answer` 提示词模块（文件删除或无任何 import）

#### Scenario: intent 无 suggest 进 clinic
- **WHEN** 用户在 `/v1/analyze/intent` 输入成长建议类问题
- **THEN** 意图图 SHALL NOT 调用 `call_clinic_agent`
- **AND** MAY 将其作为 conversation 短回复；完整建议走 clinic 入口

### Requirement: generate_response serves history only

意图图查记录 SHALL 使用模板填写 `content`，MUST NOT 再按 `target_type == "suggest"` 选择建议提示词，MUST NOT 再调用历史答题 LLM。若仍保留同步生成节点，该节点 MUST NOT 被意图查记录主路径调用。

#### Scenario: History short chain still works
- **WHEN** intent 路由到查记录
- **THEN** 系统 SHALL 使用模板填写 `content`
- **AND** SHALL NOT 调用历史答题 LLM

#### Scenario: No suggest branch in generate_response
- **WHEN** 检查查记录生成实现
- **THEN** 代码中 SHALL NOT 存在选择 `suggest_answer` 或等价 suggest 专用提示词的分支
---

### Requirement: 提供完整的目录结构说明

文档 SHALL 包含项目部署相关文件的完整目录结构图，帮助新手快速定位配置文件。

#### Scenario: 新手查看目录结构
- **WHEN** 新手打开部署指南文档
- **THEN** 文档 SHALL 展示以下目录结构：
  ```
  python_ai_talk/
  ├── docker-compose.yml          # 基线配置（定义服务骨架）
  ├── docker-compose.local.yml    # 本地开发 overlay
  ├── docker-compose.test.yml     # 测试环境 overlay
  ├── docker-compose.prod.yml     # 生产环境 overlay
  └── env/
      ├── .env.example            # 环境变量模板（提交到 Git）
      ├── .env.local              # 本地开发环境变量（不提交）
      ├── .env.test               # 测试环境变量（不提交）
      └── .env.prod               # 生产环境变量（不提交）
  ```

### Requirement: 提供本地开发环境部署指南

文档 SHALL 包含本地开发环境的完整部署步骤，从环境准备到服务启动。

#### Scenario: 本地开发环境从零开始部署
- **WHEN** 新手在本地机器上部署开发环境
- **THEN** 文档 SHALL 提供以下步骤：
  1. 环境准备（安装 Docker、Docker Compose）
  2. 克隆代码仓库
  3. 复制环境变量模板并填写必要配置
  4. 构建向量数据库（首次运行）
  5. 启动服务命令
  6. 验证服务健康状态

#### Scenario: 本地开发环境启动命令
- **WHEN** 新手执行本地开发环境启动
- **THEN** 文档 SHALL 提供可复制的完整命令：
  ```bash
  docker compose --env-file env/.env.local \
    -f docker-compose.yml \
    -f docker-compose.local.yml \
    up -d --build
  ```

### Requirement: 提供测试环境部署指南

文档 SHALL 包含测试环境的完整部署步骤，包括镜像拉取、环境变量配置、服务启动。

#### Scenario: 测试环境从零开始部署
- **WHEN** 运维人员在 Linux 服务器上部署测试环境
- **THEN** 文档 SHALL 提供以下步骤：
  1. 环境准备（安装 Docker、Docker Compose、创建网络）
  2. 登录 ACR 镜像仓库
  3. 创建环境变量文件 `.env.test`
  4. 拉取指定版本镜像
  5. 启动服务命令
  6. 验证服务健康状态

#### Scenario: 测试环境启动命令
- **WHEN** 运维人员执行测试环境启动
- **THEN** 文档 SHALL 提供可复制的完整命令：
  ```bash
  docker compose --env-file env/.env.test \
    -f docker-compose.yml \
    -f docker-compose.test.yml \
    pull && up -d --no-build
  ```

### Requirement: 提供生产环境部署指南

文档 SHALL 包含生产环境的完整部署步骤，强调安全性和回滚策略。

#### Scenario: 生产环境从零开始部署
- **WHEN** 运维人员在生产服务器上部署服务
- **THEN** 文档 SHALL 提供以下步骤：
  1. 环境准备（安装 Docker、Docker Compose、创建网络）
  2. 登录 ACR 镜像仓库
  3. 创建环境变量文件 `.env.prod`（注意密钥安全）
  4. 拉取指定版本镜像
  5. 启动服务命令
  6. 验证服务健康状态
  7. 回滚操作说明

#### Scenario: 生产环境启动命令
- **WHEN** 运维人员执行生产环境启动
- **THEN** 文档 SHALL 提供可复制的完整命令：
  ```bash
  docker compose --env-file env/.env.prod \
    -f docker-compose.yml \
    -f docker-compose.prod.yml \
    pull && up -d --no-build
  ```

### Requirement: 提供环境变量配置说明

文档 SHALL 包含所有环境变量的详细说明，包括变量名、用途、示例值、默认值。

#### Scenario: 环境变量清单查阅
- **WHEN** 新手需要配置环境变量
- **THEN** 文档 SHALL 提供环境变量清单表格，包含：
  | 变量名 | 用途 | 示例值 | 必填 |
  |--------|------|--------|------|
  | REGISTRY | ACR 仓库地址 | crpi-xxx.../pangbao-test | 是 |
  | IMAGE_TAG | 镜像版本号 | v2.0.7-beta.43 | 是 |
  | PYTHON_AI_TALK_DEEPSEEK_API_KEY | DeepSeek API 密钥 | sk-xxx | 是 |
  | PYTHON_AI_TALK_GLM_API_KEY | 智谱 GLM API 密钥 | xxx | 是 |
  | PYTHON_AI_TALK_REDIS_URL | Redis 连接地址 | redis://localhost:6379/0 | 是 |
  | PYTHON_AI_TALK_HISTORY_SERVICE_URL | history-service 地址 | http://history-service:9801 | 是 |
  | PYTHON_AI_TALK_DEVICE_SERVICE_URL | device-service 地址 | http://device-service:9803 | 是 |
  | PYTHON_AI_TALK_VOICE_SERVICE_URL | voice-service 地址 | http://voice-service:9802 | 是 |
  | PYTHON_AI_TALK_CHROMA_PERSIST_DIR | 向量库存储路径 | /app/data/chroma_db | 否 |
  | PYTHON_AI_TALK_EMBEDDING_MODEL | Embedding 模型名称 | BAAI/bge-small-zh-v1.5 | 否 |

### Requirement: 提供常见问题解答

文档 SHALL 包含部署过程中常见问题的解答，帮助新手自助排查问题。

#### Scenario: 服务启动失败排查
- **WHEN** 新手执行启动命令后服务异常
- **THEN** 文档 SHALL 提供排查步骤：
  1. 检查容器日志：`docker compose logs python-ai-talk`
  2. 检查容器状态：`docker compose ps`
  3. 检查网络连通性：`docker network inspect`
  4. 检查环境变量：`docker compose config`

#### Scenario: 镜像拉取失败排查
- **WHEN** 新手执行镜像拉取失败
- **THEN** 文档 SHALL 提供排查步骤：
  1. 检查 ACR 登录状态
  2. 检查网络连通性
  3. 检查镜像版本是否存在

#### Scenario: 服务健康检查失败排查
- **WHEN** 健康检查持续失败
- **THEN** 文档 SHALL 提供排查步骤：
  1. 检查端口监听状态
  2. 检查向量库是否已构建
  3. 检查依赖服务是否可用

### Requirement: 提供环境准备说明

文档 SHALL 包含部署前的环境准备步骤，确保基础设施就绪。

#### Scenario: Docker 安装验证
- **WHEN** 新手需要验证 Docker 是否正确安装
- **THEN** 文档 SHALL 提供验证命令：
  ```bash
  docker --version
  docker compose version
  ```

#### Scenario: Docker 网络创建
- **WHEN** 新手需要创建 Docker 网络
- **THEN** 文档 SHALL 提供创建命令：
  ```bash
  docker network create python-ai-talk-net
  ```

#### Scenario: ACR 登录
- **WHEN** 运维人员需要登录阿里云容器镜像服务
- **THEN** 文档 SHALL 提供登录命令：
  ```bash
  docker login --username=<ACR_USERNAME> \
    crpi-lff3xynwzvqxxxjk-vpc.cn-hangzhou.personal.cr.aliyuncs.com
  ```

### Requirement: 文档结构清晰

文档 SHALL 采用清晰的章节结构，便于新手按步骤操作。

#### Scenario: 文档章节结构
- **WHEN** 新手打开部署指南文档
- **THEN** 文档 SHALL 包含以下章节：
  1. 概述（项目简介、部署架构）
  2. 目录结构说明
  3. 环境准备（Docker 安装、网络创建、ACR 登录）
  4. 本地开发环境部署
  5. 测试环境部署
  6. 生产环境部署
  7. 环境变量配置说明
  8. 常见问题解答
  9. 附录（参考链接）
---
---

### Requirement: Dockerfile

系统 SHALL 分别为 `python-ai-talk` 与 `python-prediction` 提供 Dockerfile（`Dockerfile.python-ai-talk`、`Dockerfile.python-prediction`）。`python-ai-talk` 镜像可继续使用多阶段构建以容纳其运行时依赖；`python-prediction` 在本变更内 SHALL 为轻量运行时镜像。

#### Scenario: 构建 talk 镜像
- **WHEN** 执行 `docker build -f Dockerfile.python-ai-talk -t python-ai-talk:local .`
- **THEN** 构建得到可运行的 python-ai-talk 镜像

#### Scenario: 构建 prediction 镜像
- **WHEN** 执行 `docker build -f Dockerfile.python-prediction -t python-prediction:local .`
- **THEN** 构建得到可运行的 python-prediction 轻量镜像

#### Scenario: 构建开发镜像
- **WHEN** 执行 `docker build -t python-ai-talk:dev .`
- **THEN** 构建包含所有依赖的开发镜像

#### Scenario: 构建生产镜像
- **WHEN** 执行 `docker build --target=production -t python-ai-talk:prod .`
- **THEN** 构建轻量级生产镜像，仅包含运行时依赖

#### Scenario: 镜像体积优化
- **WHEN** 构建生产镜像
- **THEN** 镜像体积不超过 1GB


### Requirement: Docker Compose 配置

系统 SHALL 在 go_ai_talk 的 docker-compose.microservices.yml 中新增 python-ai-talk 服务配置。

#### Scenario: 本地开发环境
- **WHEN** 在 go_ai_talk 目录执行 `docker-compose -f manifest/docker/docker-compose.microservices.yml up`
- **THEN** python-ai-talk 服务启动，并加入 go-ai-talk-net 网络

#### Scenario: 服务依赖
- **WHEN** docker-compose 启动
- **THEN** python-ai-talk 服务在 history-service 和 device-service 启动后启动

#### Scenario: 环境变量注入
- **WHEN** docker-compose 启动
- **THEN** python-ai-talk 服务从环境变量获取配置（DEEPSEEK_API_KEY, REDIS_URL 等）

#### Scenario: Volume 挂载
- **WHEN** docker-compose 启动
- **THEN** chroma-data 和 embedding-models Volumes 被挂载到容器

### Requirement: 生产环境配置

系统 SHALL 在 docker-compose.microservices.prod.yml 中新增 python-ai-talk 服务的生产配置。

#### Scenario: 生产镜像
- **WHEN** 启动生产环境
- **THEN** python-ai-talk 使用 `${REGISTRY}/python-ai-talk:${IMAGE_TAG}` 镜像

#### Scenario: 生产网络
- **WHEN** 启动生产环境
- **THEN** python-ai-talk 加入 go-ai-talk-net 外部网络

### Requirement: 健康检查

系统 SHALL 提供健康检查接口 `/health`，支持 Docker healthcheck。

#### Scenario: 健康检查成功
- **WHEN** Docker 执行 healthcheck
- **THEN** `/health` 接口返回 HTTP 200

#### Scenario: 健康检查失败
- **WHEN** 服务异常
- **THEN** `/health` 接口返回非 200 状态码

### Requirement: 向量库运行时构建

系统 SHALL 在服务启动时检测向量库是否存在，不存在则自动构建。

#### Scenario: 首次启动自动构建
- **WHEN** 服务首次启动且 Chroma 数据目录为空
- **THEN** 服务自动执行向量库构建脚本

#### Scenario: 已存在向量库跳过构建
- **WHEN** 服务启动且 Chroma 数据目录已存在数据
- **THEN** 服务跳过向量库构建，直接加载现有数据
---

### Requirement: Care-alert prompt data volume is mounted

Baseline `docker-compose.yml` for python-ai-talk SHALL bind-mount a host (or named) care-alert data directory to the container path used for the global care-alert prompt and feedback ledger (default `/app/data/care_alert`). This volume SHALL be independent of the Chroma persist directory and SHALL NOT mount an empty host models directory over `/app/data/models`.

#### Scenario: Compose lists care-alert data mount
- **WHEN** an operator inspects baseline `docker-compose.yml` volumes for the python-ai-talk service
- **THEN** there is a mount whose container path is the configured care-alert prompt directory (default `/app/data/care_alert`)
- **AND** the Chroma persist mount remains present as before

#### Scenario: Prompt survives container recreate
- **WHEN** the care-alert prompt file was written under the mounted directory and the container is recreated with the same volume
- **THEN** the prompt file is still available at the mounted container path

### Requirement: Care-alert volume only for static prompt if retained

若部署仍挂载 care_alert 数据目录，该卷 SHALL 仅需承载静态 prompt（及非飞轮运行文件）；MUST NOT 再将 ledger / 对比样例飞轮持久化列为部署必达项。通识知识 MD 构建与 `mother_baby_knowledge` bootstrap MUST NOT 再作为容器启动必达步骤。

#### Scenario: Deploy without knowledge bootstrap

- **WHEN** 按当前 compose 启动 Python 服务
- **THEN** 启动 MUST NOT 因缺少 `data/knowledge` 或 `build_vector_db` 失败

#### Scenario: Intent cache cleanup remains

- **WHEN** 后台定时清理运行
- **THEN** MAY 清理低质量 `feeding_intents`；MUST NOT 要求清理通识知识集合

### Requirement: Care-alert prompt volume not required

部署 MUST NOT 再将 care_alert 数据目录挂载列为加载 system 提示词的必达项（system 已内联）。Chroma 意图缓存卷约定保持独立。

#### Scenario: Start without care_alert prompt file

- **WHEN** 容器未挂载或缺少 `data/care_alert/prompt.json`
- **THEN** care_alert analyze MUST 仍可使用内联 system 提示词运行
---

### Requirement: Docker 镜像使用 CPU-only PyTorch

Docker 镜像构建时 SHALL 使用 CPU-only PyTorch（从 https://download.pytorch.org/whl/cpu 安装），不得包含 CUDA 库。

#### Scenario: CPU-only torch 安装
- **WHEN** Docker 镜像构建时
- **THEN** torch 从 CPU 专用 index 安装，不包含 CUDA 运行时库

### Requirement: 移除未使用的 onnxruntime

Docker 镜像 SHALL 在同一 RUN 层中卸载 onnxruntime，前提是 `import chromadb` 能正常执行。如果 ChromaDB 顶层 import 强制加载 onnxruntime 导致验证失败，则保留 onnxruntime。

#### Scenario: onnxruntime 可安全移除
- **WHEN** 卸载 onnxruntime 后执行 `python -c "import chromadb"` 成功
- **THEN** onnxruntime 不进入最终镜像层

#### Scenario: onnxruntime 不可移除
- **WHEN** 卸载 onnxruntime 后执行 `python -c "import chromadb"` 失败
- **THEN** 保留 onnxruntime，仅实施 CPU-only torch 优化

### Requirement: .dockerignore 排除无关文件

Docker 构建上下文 SHALL 通过 .dockerignore 排除 .git、frontend、openspec、docs、__pycache__ 等无关文件，但保留 app、scripts/build_vector_db.py、data/knowledge 和 pyproject.toml。

#### Scenario: COPY . . 不包含无关文件
- **WHEN** Docker 构建执行 COPY . .
- **THEN** .git、frontend、openspec、docs 目录不被打包进镜像
---
---

### Requirement: Embedding 模型在镜像构建时下载并打入镜像

Docker 镜像构建流程 SHALL 在构建阶段下载配置的 Embedding 模型（默认 `BAAI/bge-small-zh-v1.5`）并写入镜像内固定目录（`/app/data/models`），不得依赖容器首次启动时从 HuggingFace Hub 下载。

#### Scenario: 构建产物包含模型缓存
- **WHEN** 完整执行应用 Dockerfile 构建
- **THEN** 最终镜像中存在 `/app/data/models` 下的模型缓存文件
- **AND** 构建阶段已执行预下载步骤（例如通过 SentenceTransformer 写入 cache_folder）

#### Scenario: 模型不进入 Git
- **WHEN** 查看版本控制忽略规则
- **THEN** `data/models/` SHALL 被 gitignore（模型不作为源码提交）

### Requirement: 运行时离线加载 Embedding 模型

应用在容器内加载 Embedding 模型时 SHALL 仅使用本地缓存，不得因缺少或检查更新而访问 HuggingFace Hub。

#### Scenario: 加载使用 local_files_only
- **WHEN** 知识向量库或喂养事件向量库初始化 Embedding
- **THEN** SentenceTransformer（或等价加载路径）以仅本地文件模式加载
- **AND** 使用与镜像内一致的缓存目录（`data/models`）

#### Scenario: 运行时环境变量强制离线
- **WHEN** 查看应用 runtime 镜像环境变量
- **THEN** 存在禁止 Hub 访问的配置（例如 `HF_HUB_OFFLINE=1` 与 `TRANSFORMERS_OFFLINE=1`）

### Requirement: Compose 不得用空目录覆盖镜像内模型

`docker-compose` 基线配置 SHALL NOT 将宿主机 `data/models`（或等价空目录）bind-mount 到容器内模型缓存路径；Chroma 持久化目录的 volume 策略保持独立。

#### Scenario: 无 models volume 覆盖
- **WHEN** 查看基线 `docker-compose.yml` 的 volumes
- **THEN** 不存在将宿主机 models 目录挂载到容器 `/app/data/models` 的条目
- **AND** `chroma_db` 持久化挂载仍可保留

#### Scenario: 启动不访问 HuggingFace
- **WHEN** 使用不含 models bind-mount 的 compose 启动已构建镜像，且运行环境无法访问 huggingface.co
- **THEN** Embedding 初始化仍能成功完成
- **AND** 服务健康检查可通过
---
---

### Requirement: 三层环境变量命名完全一致

环境变量在 .env 文件、docker-compose 注入、python 应用读取三层中 SHALL 使用完全相同的变量名，不加任何服务前缀。

#### Scenario: redis URL 配置
- **WHEN** 在 env/.env.test 中定义 `REDIS_URL=redis://redis-test:6379/0`
- **THEN** docker-compose.yml 的 environment 段 SHALL 注入 `REDIS_URL: ${REDIS_URL:-}` 到容器
- **AND** python 应用通过 `os.getenv("REDIS_URL")` 或 `settings.redis_url` SHALL 正确读取到 `redis://redis-test:6379/0`

#### Scenario: DeepSeek API 密钥配置
- **WHEN** 在 env/.env.test 中定义 `DEEPSEEK_API_KEY=sk-xxx`
- **THEN** docker-compose.yml 的 environment 段 SHALL 注入 `DEEPSEEK_API_KEY: ${DEEPSEEK_API_KEY:-}` 到容器
- **AND** python 应用通过 `settings.deepseek_api_key` SHALL 正确读取到 `sk-xxx`

### Requirement: 移除 PYTHON_AI_TALK_ 前缀

所有 .env 文件、docker-compose.yml 和兄弟仓 docker-compose.microservices.yml 中 SHALL 不得包含 `PYTHON_AI_TALK_` 前缀的环境变量。

#### Scenario: python 项目 .env 文件无前缀
- **WHEN** 运维人员查看 env/.env.test、env/.env.local、env/.env.prod
- **THEN** 文件中 SHALL NOT 出现 `PYTHON_AI_TALK_*` 形式的变量
- **AND** 所有变量名 SHALL 与 python 应用 settings.py 字段名（pydantic 转换后的大写形式）一致

#### Scenario: python 项目 docker-compose 无前缀
- **WHEN** 运维人员查看 docker-compose.yml 的 environment 段
- **THEN** 文件中 SHALL NOT 出现 `PYTHON_AI_TALK_*` 形式的变量
- **AND** environment 段 SHALL 直接引用无前缀变量，如 `REDIS_URL: ${REDIS_URL:-}`

#### Scenario: 兄弟仓 docker-compose 同步修改
- **WHEN** go_ai_talk 兄弟仓的 python-ai-talk 服务在 docker-compose.microservices.yml 中定义
- **THEN** 该服务段的 environment SHALL NOT 包含 `PYTHON_AI_TALK_*` 前缀变量
- **AND** SHALL 直接引用共享变量，如 `REDIS_URL: ${GF_REDIS_DEFAULT_ADDRESS:-redis://redis:6379/0}` 或 `DEEPSEEK_API_KEY: ${DEEPSEEK_API_KEY:-}`

### Requirement: 共享密钥命名与兄弟仓一致

与兄弟仓 go_ai_talk 共享的密钥类环境变量 SHALL 使用无前缀的标准命名。

#### Scenario: DeepSeek 密钥跨项目共享
- **WHEN** python 项目和 go 项目都需要使用 DeepSeek API
- **THEN** 两份 .env 文件 SHALL 都使用 `DEEPSEEK_API_KEY` 作为变量名
- **AND** 变量值在测试环境和生产环境 SHALL 不同（分环境配置）

#### Scenario: GLM 密钥跨项目共享
- **WHEN** python 项目和 go 项目都需要使用智谱 GLM API
- **THEN** 两份 .env 文件 SHALL 都使用 `GLM_API_KEY` 作为变量名
- **AND** 变量值在测试环境和生产环境 SHALL 不同（分环境配置）

### Requirement: 兄弟仓 voice-service 的 PYTHON_AI_TALK_URL 保持不变

兄弟仓 go_ai_talk 中 voice-service 服务段注入的 `PYTHON_AI_TALK_URL` SHALL 保持不变，因为该变量是 voice-service（go 进程）读取的，指向 python 服务地址。

#### Scenario: go 进程调用 python 服务
- **WHEN** voice-service（go 进程）需要调用 python-ai-talk 服务的 HTTP API
- **THEN** voice-service 容器内 SHALL 有 `PYTHON_AI_TALK_URL=http://python-ai-talk:8000` 环境变量
- **AND** go 进程通过 `os.Getenv("PYTHON_AI_TALK_URL")` SHALL 正确读取到该地址

### Requirement: 环境变量清单文档化

docs/deploy-guide.md SHALL 包含完整的、无前缀的环境变量清单，并标注每个变量的用途、必填性、环境差异。

#### Scenario: 变量清单查阅
- **WHEN** 运维人员或开发者需要查阅环境变量配置
- **THEN** 文档 SHALL 提供完整变量清单表格
- **AND** 表格 SHALL 标注每个变量的本地/测试/生产示例值
- **AND** SHALL NOT 出现 `PYTHON_AI_TALK_*` 形式的变量名
---

### Requirement: Care-alert prompt directory env is unprefixed and consistent

The care-alert prompt/ledger directory SHALL be configurable via an unprefixed environment variable (e.g. `CARE_ALERT_PROMPT_DIR`) that is consistent across `.env`, docker-compose injection, and Python `settings` (pydantic env mapping). Optional flywheel knobs (examples max size, rewrite batch size) SHALL follow the same unprefixed naming rule when exposed.

#### Scenario: Default and override
- **WHEN** `CARE_ALERT_PROMPT_DIR` is unset
- **THEN** the application uses the documented default path suitable for the container mount (e.g. `/app/data/care_alert` or project-relative `data/care_alert` in local runs)
- **WHEN** `CARE_ALERT_PROMPT_DIR` is set in the env file and injected by compose
- **THEN** Python settings read the same value without a `PYTHON_AI_TALK_` prefix

#### Scenario: Deploy guide lists the variable
- **WHEN** an operator consults the environment variable inventory in deploy documentation
- **THEN** `CARE_ALERT_PROMPT_DIR` (and any exposed related knobs) appear without `PYTHON_AI_TALK_` prefixes

### Requirement: 启动可一次性清空意图缓存

系统 SHALL 提供环境变量 `CLEAR_FEEDING_INTENTS_ON_STARTUP`（默认 `false`），三层同名：`.env` 文件、docker-compose 注入、`settings.py` 读取。为 true 时服务启动预热 MUST 删除并重建空的 `feeding_intents` Collection，MUST NOT 删除 `mother_baby_knowledge`。默认 false 时 MUST NOT 因启动而清空意图缓存。

#### Scenario: Clear disabled by default
- **WHEN** 未设置该变量或值为 false
- **THEN** 启动预热 SHALL NOT 删除 `feeding_intents` 中已有条目

#### Scenario: Clear enabled wipes only intent cache
- **WHEN** `CLEAR_FEEDING_INTENTS_ON_STARTUP=true` 且服务完成向量预热
- **THEN** 系统 SHALL 清空 `feeding_intents`
- **AND** SHALL NOT 清空 `mother_baby_knowledge`

#### Scenario: Three-layer same name
- **WHEN** 在 env/.env.prod 中定义 `CLEAR_FEEDING_INTENTS_ON_STARTUP=false`
- **THEN** docker-compose.yml 的 environment 段 SHALL 注入同名变量
- **AND** python `settings` SHALL 读取到对应布尔值

### Requirement: 移除退役的标准事件向量重建开关

环境文件、docker-compose、settings 与 `docs/deploy-guide.md` MUST NOT 再声明或文档化 `REBUILD_FEEDING_STANDARD_EVENTS`。

#### Scenario: Prod env has no dead rebuild flag
- **WHEN** 运维查看 env/.env.prod 与 deploy-guide 环境变量表
- **THEN** SHALL NOT 出现 `REBUILD_FEEDING_STANDARD_EVENTS`

### Requirement: No care-alert prompt-flywheel env knobs required for product loop

环境配置 MAY 保留 `CARE_ALERT_PROMPT_DIR` 供静态 `prompt.json` 加载。系统 MUST NOT 将 care_alert 反馈飞轮重写频率、ledger 路径等作为产品闭环的必需配置；删除飞轮后相关可选 knobs MAY 从 settings / `.env.example` 移除。

#### Scenario: Analyze works with static prompt dir only

- **WHEN** 配置了可读的 care_alert prompt 目录且其中有有效静态模板
- **THEN** analyze 可运行且不依赖飞轮重写相关环境变量

### Requirement: Care-alert prompt dir env optional or removed

`CARE_ALERT_PROMPT_DIR`（或等价）MUST NOT 再作为加载 care_alert system 提示词的必需配置。实现 MAY 从 settings 删除该字段。

#### Scenario: Analyze without CARE_ALERT_PROMPT_DIR

- **WHEN** 环境未设置 care_alert prompt 目录
- **THEN** care_alert 仍使用代码内 `system.py` 常量构建 system 提示词
---

### Requirement: Docker healthcheck 路径正确

Dockerfile 中的 HEALTHCHECK 命令 SHALL 使用正确的健康检查路径 `/v1/health`，与 FastAPI 路由定义保持一致。

#### Scenario: 容器健康检查成功
- **WHEN** 容器正常运行且服务已启动
- **THEN** Docker healthcheck SHALL 返回 0（成功）
- **AND** 容器状态 SHALL 显示为 healthy

#### Scenario: 服务未启动时健康检查失败
- **WHEN** 服务未启动或已崩溃
- **THEN** Docker healthcheck SHALL 返回非 0（失败）
- **AND** 达到重试次数后容器状态 SHALL 变为 unhealthy

### Requirement: uvicorn worker 数量配置合理

Docker 部署的 uvicorn worker 数量 SHALL 配置为 1，避免多 worker 导致的内存和 CPU 浪费。

#### Scenario: 单 worker 模式启动
- **WHEN** 容器启动
- **THEN** uvicorn SHALL 以 1 个 worker 进程运行
- **AND** 内存占用 SHALL 低于多 worker 模式
---
---

### Requirement: 模块级单例延迟初始化

所有模块级单例（包括 `llm_client`、`vector_store`、`http_client`、`event_cache`、`event_vector_store`）SHALL 采用延迟初始化模式，import 阶段不连接任何外部依赖。

#### Scenario: import 阶段不连接外部依赖
- **WHEN** 执行 `from app.main import app`
- **THEN** Redis 连接 SHALL 未建立
- **AND** ChromaDB 客户端 SHALL 未初始化
- **AND** Embedding 模型 SHALL 未加载
- **AND** 服务 SHALL 能够正常启动

#### Scenario: 第一次使用时自动初始化
- **WHEN** 首次调用 `llm_client.invoke()`
- **THEN** `RedisGate` SHALL 自动初始化
- **AND** Redis 连接 SHALL 建立
- **AND** 后续调用直接复用已初始化的实例

### Requirement: 服务启动健壮性

即使外部依赖（Redis、history-service 等）不可用，服务 SHALL 能够正常启动并响应健康检查请求。

#### Scenario: Redis 不可用时服务仍可启动
- **WHEN** Redis 服务不可用
- **THEN** FastAPI 应用 SHALL 正常启动
- **AND** `/v1/health` 接口 SHALL 正常响应
- **AND** 需要 Redis 的请求 SHALL 返回明确的错误信息

#### Scenario: 向量库不可用时服务仍可启动
- **WHEN** ChromaDB 数据目录损坏或 Embedding 模型加载失败
- **THEN** FastAPI 应用 SHALL 正常启动
- **AND** `/v1/health` 接口 SHALL 正常响应
- **AND** 需要向量库的请求 SHALL 返回明确的错误信息

### Requirement: 启动钩子后台预热

向量存储和事件向量存储 SHALL 在应用启动钩子中以非阻塞方式后台预热，减少第一次请求的延迟。

#### Scenario: 启动后后台预热向量库
- **WHEN** 应用启动完成
- **THEN** 后台 SHALL 自动开始初始化向量存储
- **AND** 不阻塞服务启动
- **AND** 初始化完成后后续请求直接使用
---
---

### Requirement: 服务运行于 Python 3.12

Python AI Talk 服务的运行时与依赖声明 SHALL 使用 Python 3.12（不得低于 3.12，也不得将正式运行时目标设为 3.13+）。

#### Scenario: pyproject 约束为 3.12
- **WHEN** 查看 `pyproject.toml` 中的 Python 版本约束
- **THEN** 约束要求 Python 3.12.x（例如 `>=3.12,<3.13` 或等价写法），且 black `target-version` 包含 `py312`

#### Scenario: 项目约束文档同步
- **WHEN** 查看 `openspec/project.md` 技术栈说明
- **THEN** 语言版本表述为 Python 3.12（或明确锁定在 3.12.x）

### Requirement: Docker 基础镜像为 Python 3.12

生产与测试用的应用镜像 SHALL 基于官方 `python:3.12-slim`（或同主版本的 slim 变体），两阶段构建的 builder 与 runtime 阶段均须使用 3.12。

#### Scenario: Dockerfile 使用 3.12-slim
- **WHEN** 查看根目录 `Dockerfile`
- **THEN** builder 与最终阶段的 `FROM` 均为 `python:3.12-slim`（或等价的 3.12 slim 镜像）
- **AND** 从 builder 复制 `site-packages` 的路径指向 `python3.12`

#### Scenario: 容器内解释器版本
- **WHEN** 在构建完成的应用容器中执行 `python --version`
- **THEN** 输出版本为 Python 3.12.x

### Requirement: 3.12 下保留现有 Chroma 与瘦镜像构建策略

升级 Python 后，Docker 构建 SHALL 继续使用当前依赖主版本策略（含 `chromadb==0.4.*`），并保留 CPU-only torch 与同层卸载 onnxruntime（在 `import chromadb` 成功前提下）的构建流程。

#### Scenario: chromadb 0.4 可安装且可 import
- **WHEN** 在 `python:3.12-slim` builder 中按现有流水线安装依赖（允许源码编译 `chroma-hnswlib`）
- **THEN** 安装成功
- **AND** 在按策略卸载 onnxruntime 后（或回退保留后）执行 `python -c "import chromadb"` 成功

#### Scenario: 应用可启动
- **WHEN** 使用升级后的镜像启动 uvicorn（`app.main:app`）
- **THEN** 进程正常加载应用，不因 f-string 反斜杠语法限制产生 `SyntaxError`
- **AND** `/v1/health` 健康检查可通过
---
---

### Requirement: Redis 集群模式连接支持

Redis 闸门模块 SHALL 支持逗号分隔的多节点 Redis 集群 URL，通过手动解析节点地址并使用 `startup_nodes` 参数创建 `RedisCluster` 客户端。

#### Scenario: 三节点集群 URL 解析成功
- **WHEN** `redis_url` 配置为 `redis://host1:7001,host2:7002,host3:7003`
- **THEN** RedisGate SHALL 正确解析出三个节点并创建集群客户端
- **AND** 不抛出 `ValueError: Port could not be cast to integer value` 异常

#### Scenario: 单机 Redis URL 正常工作
- **WHEN** `redis_url` 配置为 `redis://localhost:6379/0`（不含逗号）
- **THEN** RedisGate SHALL 创建单机 Redis 客户端
- **AND** 行为与修改前保持一致

### Requirement: 统一使用异步 Redis 客户端

Redis 闸门模块 SHALL 全部使用异步 Redis 客户端（`redis.asyncio`），包括单机模式和集群模式，确保所有 Redis 操作都是非阻塞的。

#### Scenario: 单机模式使用异步客户端
- **WHEN** 配置为单机 Redis
- **THEN** `self._redis` SHALL 是 `redis.asyncio.Redis` 实例
- **AND** 所有方法（`acquire`、`_release_script_exec`、`get_current_inflight`）使用 `await` 调用均可正常工作

#### Scenario: 集群模式使用异步客户端
- **WHEN** 配置为 Redis 集群
- **THEN** `self._redis` SHALL 是 `redis.asyncio.cluster.RedisCluster` 实例
- **AND** 所有方法（`acquire`、`_release_script_exec`、`get_current_inflight`）使用 `await` 调用均可正常工作

### Requirement: Lua 脚本在集群模式下可用

Redis 闸门的并发控制 SHALL 在集群模式下正常工作，使用 Lua 脚本实现的原子操作 SHALL 正确执行。

#### Scenario: 集群模式下获取许可成功
- **WHEN** 当前并发数小于 `max_in_flight`
- **THEN** `acquire` 方法 SHALL 成功获取许可并增加计数器
- **AND** 返回值为 1

#### Scenario: 集群模式下获取许可失败
- **WHEN** 当前并发数已达到 `max_in_flight`
- **THEN** `acquire` 方法 SHALL 返回 0
- **AND** 进入等待重试循环

#### Scenario: 集群模式下释放许可
- **WHEN** 调用释放许可操作
- **THEN** 计数器 SHALL 减 1
- **AND** 不小于 0
---
---

### Requirement: ClusterNode startup nodes

Redis 闸门在集群模式下 SHALL 使用 `redis.asyncio.cluster.ClusterNode` 实例列表作为 `RedisCluster` 的 `startup_nodes`，不得传入裸 `dict`。

#### Scenario: 集群客户端创建成功
- **WHEN** `redis_url` 含逗号且解析出至少一个有效节点
- **THEN** `RedisGate` 初始化 SHALL 成功创建 `redis.asyncio.cluster.RedisCluster`
- **AND** SHALL NOT 抛出 `AttributeError: 'dict' object has no attribute 'host'`

#### Scenario: 单机模式不受影响
- **WHEN** `redis_url` 不含逗号
- **THEN** `RedisGate` SHALL 仍创建 `redis.asyncio.Redis` 单机客户端

### Requirement: 多节点逗号 URL 完整解析

Redis 闸门 SHALL 正确解析形如 `redis://host1:7001,host2:7002,host3:7003` 的 URL，包括无 `redis://` scheme 的后续节点段。

#### Scenario: 三节点全部进入 startup_nodes
- **WHEN** `redis_url` 为 `redis://host1:7001,host2:7002,host3:7003`
- **THEN** `startup_nodes` SHALL 包含三个 `ClusterNode`（host/port 分别为三组）
- **AND** SHALL NOT 仅包含第一个节点

#### Scenario: 首节点携带密码时共享
- **WHEN** 首节点 URL 含密码（如 `redis://:secret@host1:7001,host2:7002`）
- **THEN** 创建 `RedisCluster` 时 SHALL 使用该密码参数
---
---

### Requirement: eval 使用 redis-py 兼容签名

Redis 闸门执行 Lua 时 SHALL 使用 redis-py 支持的 `eval(script, numkeys, *keys_and_args)`（或等价的 `register_script` + `keys`/`args` 调用约定），不得向 `eval` 传入不被支持的 `keys=`/`args=` 关键字参数。

#### Scenario: acquire 不再因 keys 关键字失败
- **WHEN** `RedisGate.acquire` 执行获取许可的 Lua 脚本
- **THEN** 调用 SHALL NOT 抛出 `unexpected keyword argument 'keys'`
- **AND** 在 Redis 可用且未超限时 SHALL 成功获取许可（返回成功路径）

#### Scenario: release 不再因 keys 关键字失败
- **WHEN** 上下文退出触发释放许可
- **THEN** 释放 Lua 调用 SHALL NOT 因 `keys=` 关键字参数失败
- **AND** 成功路径下计数器 SHALL 按脚本逻辑递减

### Requirement: 单机与集群共用同一调用方式

单机 `Redis` 与集群 `RedisCluster` 客户端 SHALL 使用同一套 eval/脚本调用封装，避免仅某一模式可用。

#### Scenario: 集群模式下 Clinic 流式可过闸门
- **WHEN** 服务配置为集群 `redis_url` 且 LLM 流式调用进入闸门
- **THEN** `acquire`/`release` SHALL 可完成而不因 eval API 错误中断 ASGI 任务组
---
---

### Requirement: 静音 chromadb posthog telemetry ERROR

系统 SHALL 防止 `chromadb.telemetry.product.posthog` 在向量查询/更新时以 ERROR 级别刷屏（含 `capture() takes 1 positional argument but 3 were given`）。

#### Scenario: 启动后 logger 级别足够高
- **WHEN** 应用进程完成日志配置并开始处理请求
- **THEN** logger `chromadb.telemetry.product.posthog` 的有效级别 SHALL 为 CRITICAL 或更高（或等价地不输出 ERROR）
- **AND** 正常向量查询日志中 SHALL NOT 出现该 logger 的 ERROR 行

### Requirement: 使用正确的遥测环境变量

系统 SHALL 使用 chromadb 认可的 `ANONYMIZED_TELEMETRY` 表达禁用匿名遥测的意图，不得依赖无效的 `CHROMA_TELEMETRY` 作为唯一控制手段。

#### Scenario: 进程与 compose 对齐
- **WHEN** 服务通过 Docker Compose 或本地进程启动
- **THEN** 环境中 SHALL 设置 `ANONYMIZED_TELEMETRY=False`（或等价假值）
- **AND** 文档/compose 中若仍保留 `CHROMA_TELEMETRY`，不得将其当作有效 chromadb 开关依赖

### Requirement: 可选约束 posthog 主版本

依赖声明 SHALL 将 `posthog` 约束在与 chromadb 0.4.x 兼容的范围（`<6`），除非构建环境证明无法满足该约束。

#### Scenario: 安装后 posthog 主版本小于 6
- **WHEN** 按项目依赖安装运行时包
- **THEN** 已安装的 `posthog` 主版本 SHALL 小于 6
- **AND** chromadb telemetry 调用 SHALL NOT 因 `capture()` 参数个数错误而失败（即便 logger 已静音）
---
---

### Requirement: 增量更新

系统 SHALL 支持向量库的增量更新，避免每次全量重建。

#### Scenario: 检测新增文档
- **WHEN** 脚本执行时检测到新增文档
- **THEN** 脚本仅对新增文档进行 embedding 和写入

#### Scenario: 检测更新文档
- **WHEN** 脚本执行时检测到已更新的文档
- **THEN** 脚本删除旧向量，重新 embedding 并写入新向量

### Requirement: 向量库验证

系统 SHALL 在构建完成后验证向量库的完整性。

#### Scenario: 验证向量数量
- **WHEN** 脚本完成构建
- **THEN** 脚本统计向量数量并输出

#### Scenario: 验证检索功能
- **WHEN** 脚本完成构建
- **THEN** 脚本执行一次检索测试，验证检索功能正常

### Requirement: 系统构建向量数据库

系统 SHALL 构建Chroma向量数据库，将母婴知识文档和喂养事件转换为向量并存储。

#### Scenario: 构建母婴知识向量库
- **WHEN** Docker构建阶段执行构建脚本
- **THEN** 加载data/knowledge目录下的文档
- **AND** 切分文档为chunks
- **AND** 将chunks转换为向量并存储到`mother_baby_knowledge` Collection

#### Scenario: 构建喂养事件向量库
- **WHEN** 服务启动时初始化
- **THEN** 获取事件字典
- **AND** 将标准事件名和动作变体转换为向量
- **AND** 存储到`feeding_events` Collection

#### Scenario: Docker构建阶段自动构建
- **WHEN** 构建Docker镜像
- **THEN** 自动执行构建脚本
- **AND** 将向量数据库打包进镜像

#### Scenario: 首次启动时自动构建
- **WHEN** 服务首次启动
- **AND** 向量数据库为空
- **THEN** 自动构建向量数据库
- **AND** 确保服务正常启动

#### Scenario: 增量更新
- **WHEN** 事件字典更新
- **THEN** 系统检测变化
- **AND** 增量更新喂养事件向量库
- **AND** 不影响母婴知识向量库
---
---

### Requirement: 向量数据库概念教学文档

系统 SHALL 提供向量数据库完整教学文档，从基础概念到实际使用的详细说明，适合零基础用户阅读。

#### Scenario: 零基础用户理解向量数据库
- **WHEN** 用户阅读教学文档第一章
- **THEN** 用户理解什么是向量数据库、为什么需要向量数据库、向量数据库与传统数据库的区别

#### Scenario: 理解 Embedding 概念
- **WHEN** 用户阅读教学文档第二章
- **THEN** 用户理解什么是 Embedding、Embedding 如何将文本转换为向量、BGE-small-zh-v1.5 模型的特点

#### Scenario: 理解 Chroma 向量数据库
- **WHEN** 用户阅读教学文档第三章
- **THEN** 用户理解 Chroma 是什么、Chroma 的核心概念（Collection、Embedding、Query）、Chroma 的使用场景

### Requirement: 环境准备教学

系统 SHALL 在教学文档中详细说明如何准备向量数据库运行环境。

#### Scenario: Python 环境安装
- **WHEN** 用户按照文档操作
- **THEN** 用户成功安装 Python 3.11+ 和必要的依赖包

#### Scenario: 依赖包安装
- **WHEN** 用户执行 `pip install chromadb sentence-transformers`
- **THEN** 用户成功安装 Chroma 和 BGE-small-zh-v1.5 相关依赖

#### Scenario: 模型下载说明
- **WHEN** 用户首次运行构建脚本
- **THEN** 用户理解 BGE-small-zh-v1.5 模型会自动下载到本地

### Requirement: 知识库准备教学

系统 SHALL 在教学文档中详细说明如何准备知识库文档。

#### Scenario: 文档格式说明
- **WHEN** 用户阅读文档格式说明
- **THEN** 用户理解支持的文档格式（Markdown、TXT）、文档命名规范、文档内容要求

#### Scenario: 知识库目录结构
- **WHEN** 用户查看知识库目录结构说明
- **THEN** 用户理解如何组织知识库文件（按主题分类、子目录结构）

#### Scenario: 示例文档提供
- **WHEN** 用户查看示例文档
- **THEN** 用户理解文档内容应包含哪些要素（问题、答案、注意事项等）

### Requirement: 向量库构建教学

系统 SHALL 在教学文档中详细说明如何构建向量数据库。

#### Scenario: 执行构建脚本
- **WHEN** 用户执行 `python scripts/build_vector_db.py`
- **THEN** 用户成功构建向量数据库，且理解每个步骤的作用

#### Scenario: 构建过程日志
- **WHEN** 用户执行构建脚本
- **THEN** 用户通过日志了解构建进度（文档加载、切分、Embedding、写入）

#### Scenario: 构建结果验证
- **WHEN** 用户执行验证命令
- **THEN** 用户确认向量数据库构建成功，包含预期数量的向量

### Requirement: 向量库使用教学

系统 SHALL 在教学文档中详细说明如何使用向量数据库进行检索。

#### Scenario: 基本检索操作
- **WHEN** 用户按照文档示例代码操作
- **THEN** 用户成功从向量数据库中检索到相关知识

#### Scenario: 检索参数说明
- **WHEN** 用户阅读检索参数说明
- **THEN** 用户理解 n_results（返回数量）、where（过滤条件）等参数的作用

#### Scenario: 检索结果解析
- **WHEN** 用户查看检索结果
- **THEN** 用户理解结果包含的内容（文档内容、相似度分数、元数据）

### Requirement: 向量库维护教学

系统 SHALL 在教学文档中详细说明如何维护向量数据库。

#### Scenario: 增量更新
- **WHEN** 用户新增知识库文档后重新执行构建脚本
- **THEN** 用户成功实现向量库的增量更新

#### Scenario: 全量重建
- **WHEN** 用户需要全量重建向量库
- **THEN** 用户理解如何删除旧数据并重新构建

#### Scenario: 备份与恢复
- **WHEN** 用户阅读备份恢复说明
- **THEN** 用户理解如何备份 Chroma 数据目录、如何从备份恢复

### Requirement: 常见问题解答

系统 SHALL 在教学文档中提供常见问题解答，帮助用户解决使用过程中遇到的问题。

#### Scenario: 模型下载失败
- **WHEN** 用户遇到模型下载失败问题
- **THEN** 用户在 FAQ 中找到解决方案（更换下载源、手动下载等）

#### Scenario: 构建速度慢
- **WHEN** 用户遇到构建速度慢问题
- **THEN** 用户在 FAQ 中找到优化建议（使用 GPU、减少文档数量等）

#### Scenario: 检索结果不准确
- **WHEN** 用户遇到检索结果不准确问题
- **THEN** 用户在 FAQ 中找到优化建议（调整 n_results、优化文档内容等）

### Requirement: 代码注释规范

系统 SHALL 在所有代码文件中添加详细的中文业务逻辑注释，方便用户跟踪解读。

#### Scenario: 构建脚本注释
- **WHEN** 用户阅读 `scripts/build_vector_db.py`
- **THEN** 用户通过注释理解每个函数、每个步骤的业务逻辑

#### Scenario: 向量存储服务注释
- **WHEN** 用户阅读 `app/services/vector_store.py`
- **THEN** 用户通过注释理解向量存储的初始化、检索、更新等操作的业务逻辑

#### Scenario: API 接口注释
- **WHEN** 用户阅读 `app/api/routes.py`
- **THEN** 用户通过注释理解每个接口的功能、输入输出、业务流程

---

### Requirement: 双服务 Compose 基线

本仓基线 `docker-compose.yml` SHALL 同时定义 `python-ai-talk` 与 `python-prediction` 两个服务骨架（build、healthcheck、必要 environment 占位）。基线 MUST NOT 为两服务声明宿主机 `ports`（ports 由 local/test/prod overlay 提供，避免合并叠加）。

#### Scenario: 基线含两服务
- **WHEN** 运维查看基线 `docker-compose.yml`
- **THEN** 存在 service 键 `python-ai-talk` 与 `python-prediction`
- **AND** 两服务均无宿主机 ports 映射

### Requirement: python-prediction 镜像与 overlay 端口

local overlay SHALL 将 `python-prediction` 映射为本地镜像 `go-ai-talk/python-prediction:local`，宿主机端口 `8001:8001`，并加入外部网络 `go-ai-talk-net`。test overlay SHALL 使用 `${REGISTRY}/python-prediction:${PYTHON_PREDICTION_IMAGE_TAG}`，宿主机端口 `18001:8001`，网络 `go-ai-talk-test-net`。prod overlay SHALL 使用 `${REGISTRY}/python-prediction:${PYTHON_PREDICTION_IMAGE_TAG}`，宿主机端口 `8001:8001`，网络 `go-ai-talk-net`。prediction 的镜像 tag MUST NOT 回退到共用 `IMAGE_TAG`。

#### Scenario: 本地端口
- **WHEN** 使用 local overlay 启动
- **THEN** 宿主机可经 `8001` 访问 prediction 健康检查

#### Scenario: 测试端口
- **WHEN** 使用 test overlay 启动
- **THEN** 宿主机可经 `18001` 访问 prediction（容器内 8001）

#### Scenario: 生产镜像名（分版本）
- **WHEN** 使用 prod overlay 启动且 `PYTHON_PREDICTION_IMAGE_TAG=v0.1.3`
- **THEN** prediction 的 image 为 `${REGISTRY}/python-prediction:v0.1.3`

### Requirement: talk Dockerfile 文件名

python-ai-talk 的生产镜像构建文件 SHALL 为仓库根目录 `Dockerfile.python-ai-talk`。Compose build 段与 CI MUST 引用该路径（不再以未加服务后缀的 `Dockerfile` 作为权威构建文件）。

#### Scenario: compose 指向 talk Dockerfile
- **WHEN** 查看基线中 `python-ai-talk` 的 build.dockerfile
- **THEN** 值为 `Dockerfile.python-ai-talk`

### Requirement: prediction Dockerfile

系统 SHALL 提供 `Dockerfile.python-prediction`，用于构建可运行健康检查与按宝宝学习/推理的镜像。该镜像 MUST 允许安装 sklearn 及同类轻量数值依赖，以支持树模型重建与推理；MUST NOT 为满足本变更而安装与 talk 相同的 torch / chromadb / sentence-transformers 重依赖。

#### Scenario: 轻量构建文件存在
- **WHEN** 执行 `docker build -f Dockerfile.python-prediction -t python-prediction:local .`
- **THEN** 构建成功且容器内健康检查可通过
- **AND** 镜像 MUST NOT 仅因本变更而打入 torch / chromadb / sentence-transformers

### Requirement: 可选预留 PYTHON_PREDICTION_URL

基线或 `.env.example` MUST 文档化 `PYTHON_PREDICTION_URL`（默认同网地址 `http://python-prediction:8001`）。`python-ai-talk` 在预测问答选轨时 MAY 经 Go 内部 GET 完成，MUST NOT 把 Flutter 客户端直连该 URL 作为产品路径。Go 对 prediction 的学习/推理调用 MUST 使用该 URL（或等价同网地址）。`python-prediction` 拉取首训或 CUD 重建样本时 MUST 使用既有 history 列表接口，MUST 能配置同网 history 基址。prediction MUST 能读取事件目录中的 `eventType`、`parentId` 与预约标志，以便去掉预约并按根出口。Pro 路径 MUST NOT 再依赖 `mergePredict` 决定出口形状。

#### Scenario: 文档或 env 模板出现预留
- **WHEN** 检查 `.env.example` 或基线 environment
- **THEN** 可见 `PYTHON_PREDICTION_URL` 占位或其文档说明
- **AND** 现有意图预测行为不因该预留而改变

#### Scenario: Go 可定位 prediction 服务

- **WHEN** 同网部署且配置了默认 `PYTHON_PREDICTION_URL`
- **THEN** Go MUST 能向 `python-prediction:8001`（或配置值）发起学习/推理 HTTP

#### Scenario: prediction 能读合并预测标志

- **WHEN** prediction 为某宝宝生成 Pro 出口
- **THEN** 其 MUST 能从事件目录得到各事件的亲子关系与预约标志
- **AND** MUST NOT 仅凭 history 行 `eventId` 忽略根与子的从属关系

### Requirement: python-prediction MUST 能配置 Redis 与 Pro 投递依赖

`python-prediction` MUST 能读取 `REDIS_URL`、`HISTORY_SERVICE_URL` 与共享内部密钥，以便读取 ML 窗与事件目录。镜像 MUST 安装 Redis 客户端。MUST NOT 把 prediction 训推端口作为 Flutter 产品路径。MUST NOT 要求 Python 为写 Pro 数字键而配置 Rabbit 投递或 `VOICE_SERVICE_URL`。Go MUST 能配置 `PYTHON_PREDICTION_URL` 并向 prediction 取学习/推理 JSON。

#### Scenario: compose 注入写键依赖

- **WHEN** 按基线 compose 启动 python-prediction
- **THEN** 容器环境 MUST 能提供 Redis 与 history 同网基址
- **AND** MUST 仍挂载宝宝模型卷

#### Scenario: Python 不再承担 Pro 投递

- **WHEN** prediction 完成一次成功的 infer 或 deliver
- **THEN** 进程 MUST NOT 以写 Pro pending 或 PUBLISH 展示频道作为成功条件
- **AND** Go MUST 仍能通过 `PYTHON_PREDICTION_URL` 取得预测 JSON

### Requirement: python-prediction MUST 挂载宝宝模型卷

`python-prediction` 运行时 MUST 将按宝宝的模型目录落到可持久卷。容器重建后，已训模型 MUST 仍可加载。MUST NOT 把宝宝模型提交进 Git。

#### Scenario: 重建后仍可推理

- **WHEN** 某宝宝模型已写入卷，随后仅重建 prediction 容器且卷保留
- **THEN** 对该宝宝的推理 MUST 仍能加载既有模型
- **AND** MUST NOT 仅因容器重建要求从零收集全部历史才能推理

### Requirement: 部署按服务独立镜像 tag

test 与 prod overlay 中，`python-ai-talk` 的 image tag SHALL 取自 `PYTHON_AI_TALK_IMAGE_TAG`（过渡期 MAY 回退 `${PYTHON_AI_TALK_IMAGE_TAG:-${IMAGE_TAG}}`）。`python-prediction` 的 image tag SHALL 取自 `PYTHON_PREDICTION_IMAGE_TAG`，且 MUST NOT 与 talk 强制同号。`.env.example` MUST 同时文档化这两个变量，并标明共用 `IMAGE_TAG` 已废弃为双服务默认。

#### Scenario: 两服务可钉不同版本
- **WHEN** `.env` 中 `PYTHON_AI_TALK_IMAGE_TAG=v0.0.7` 且 `PYTHON_PREDICTION_IMAGE_TAG=v0.1.3`
- **THEN** talk 镜像为 `${REGISTRY}/python-ai-talk:v0.0.7`
- **AND** prediction 镜像为 `${REGISTRY}/python-prediction:v0.1.3`

#### Scenario: talk 过渡回退 IMAGE_TAG
- **WHEN** 未设置 `PYTHON_AI_TALK_IMAGE_TAG` 但设置了 `IMAGE_TAG=v0.0.7`
- **THEN** talk 镜像仍可为 `${REGISTRY}/python-ai-talk:v0.0.7`
- **AND** prediction MUST 仍要求显式 `PYTHON_PREDICTION_IMAGE_TAG`（不得因此静默使用 `v0.0.7`）

### Requirement: Split service image tags remain distinct

Deployment and CI MUST allow `python-ai-talk` and `python-prediction` to use distinct image tags (`PYTHON_AI_TALK_IMAGE_TAG` / `PYTHON_PREDICTION_IMAGE_TAG` or equivalents). The system SHALL NOT require both services to share a single `IMAGE_TAG` after the split.

#### Scenario: Distinct tags accepted

- **WHEN** talk 与 prediction 配置了不同的镜像 tag
- **THEN** 部署契约 MUST 接受二者独立，MUST NOT 强制共用单一 IMAGE_TAG

