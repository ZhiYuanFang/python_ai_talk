# Spec Delta

## MODIFIED Requirements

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
