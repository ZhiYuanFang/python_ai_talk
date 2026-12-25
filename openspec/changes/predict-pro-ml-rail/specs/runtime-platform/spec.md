# Spec Delta

## MODIFIED Requirements

### Requirement: prediction Dockerfile

系统 SHALL 提供 `Dockerfile.python-prediction`，用于构建可运行健康检查与按宝宝机器学习训练/推理的镜像。该镜像 MUST 允许安装 sklearn 及同类轻量数值依赖；MUST NOT 为满足本变更而安装与 talk 相同的 torch / chromadb / sentence-transformers 重依赖。

#### Scenario: 轻量构建文件存在

- **WHEN** 执行 `docker build -f Dockerfile.python-prediction -t python-prediction:local .`
- **THEN** 构建成功且容器内健康检查可通过
- **AND** 镜像 MUST NOT 仅因本变更而打入 torch / chromadb / sentence-transformers

### Requirement: 可选预留 PYTHON_PREDICTION_URL

基线或 `.env.example` MUST 文档化 `PYTHON_PREDICTION_URL`（默认同网地址 `http://python-prediction:8001`）。`python-ai-talk` 在预测问答选轨时 MAY 经 Go 内部 GET 完成，MUST NOT 把 Flutter 客户端直连该 URL 作为产品路径。Go 对 prediction 的训练/推理调用 MUST 使用该 URL（或等价同网地址）。`python-prediction` 拉取最近 30 条非预约训练/推理样本时 MUST 使用既有 history 列表接口，MUST 能配置同网 history 基址。

#### Scenario: 文档或 env 模板出现预留

- **WHEN** 检查 `.env.example` 或基线 environment
- **THEN** 可见 `PYTHON_PREDICTION_URL` 占位或其文档说明
- **AND** 现有意图预测行为不因该预留而改变

#### Scenario: Go 可定位 prediction 服务

- **WHEN** 同网部署且配置了默认 `PYTHON_PREDICTION_URL`
- **THEN** Go MUST 能向 `python-prediction:8001`（或配置值）发起训练/推理 HTTP

## ADDED Requirements

### Requirement: python-prediction MUST 挂载宝宝模型卷

`python-prediction` 运行时 MUST 将按宝宝的模型目录落到可持久卷。容器重建后，已训模型 MUST 仍可加载。MUST NOT 把宝宝模型提交进 Git。

#### Scenario: 重建后仍可推理

- **WHEN** 某宝宝模型已写入卷，随后仅重建 prediction 容器且卷保留
- **THEN** 对该宝宝的推理 MUST 仍能加载既有模型
- **AND** MUST NOT 仅因容器重建要求从零收集全部历史才能推理
