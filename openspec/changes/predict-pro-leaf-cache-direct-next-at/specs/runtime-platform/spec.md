# Spec Delta

## MODIFIED Requirements

### Requirement: 可选预留 PYTHON_PREDICTION_URL

基线或 `.env.example` MUST 文档化 `PYTHON_PREDICTION_URL`（默认同网地址 `http://python-prediction:8001`）。`python-ai-talk` 在预测问答选轨时 MAY 经 Go 内部 GET 完成，MUST NOT 把 Flutter 客户端直连该 URL 作为产品路径。Go 对 prediction 的学习/推理调用 MUST 使用该 URL（或等价同网地址）。`python-prediction` 拉取首训或 CUD 重建样本时 MUST 使用既有 history 列表接口，MUST 能配置同网 history 基址。prediction MUST 能读取事件目录中的 `eventType`、`parentId` 与预约标志，以便去掉预约并为每条叶子结果填写 `rootEventId`。Pro 路径 MUST NOT 再依赖 `mergePredict` 决定出口形状，MUST NOT 按根只留胜出子。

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
- **AND** 有子时 MUST 能为每条叶子结果填写所属 `rootEventId`
