# Spec Delta

## ADDED Requirements

### Requirement: python-prediction MUST 能配置 Redis 与 Pro 投递依赖

`python-prediction` MUST 能读取 `REDIS_URL`、Rabbit 管理 API、`DEVICE_SERVICE_URL`、`HISTORY_SERVICE_URL`、`VOICE_SERVICE_URL` 与共享内部密钥。镜像 MUST 安装 Redis 客户端。MUST NOT 把 prediction 训推或写键端口作为 Flutter 产品路径。

#### Scenario: compose 注入写键依赖

- **WHEN** 按基线 compose 启动 python-prediction
- **THEN** 容器环境 MUST 能提供 Redis 与兄弟仓同网基址
- **AND** MUST 仍挂载宝宝模型卷
