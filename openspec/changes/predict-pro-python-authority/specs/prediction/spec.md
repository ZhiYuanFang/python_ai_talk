# Spec Delta

## MODIFIED Requirements

### Requirement: python-prediction SHALL 按宝宝在线学习

`python-prediction` MUST 按 `deviceNo` 隔离支持增量更新的模型。首训样本 MUST 为该宝宝去掉预约后按发生时刻最近最多 100 条非预约历史，MUST 混合各事件，MUST NOT 按预测桶切开训练。预约 MUST NOT 进入学习样本。样本 MUST 经 `GET /device/history/api/v2/list` 的 `page`+`pageSize` 拉取。`infer`/`train`/`status` MUST NOT 直写 Go Redis。`deliver` 在学习与推理成功后 MUST 权威写入 Pro Redis 键。非预约合计不足 30 条时 MUST NOT 首训。

#### Scenario: 满 30 条用最多 100 条首训

- **WHEN** 宝宝非预约合计不少于 30 条且尚无在线模型
- **THEN** 系统 MUST 用当时最近最多 100 条非预约完成首训
- **AND** MUST NOT 等待攒满 100 条才首次训练

#### Scenario: 不足 30 条不首训

- **WHEN** 最近非预约历史少于 30 条
- **THEN** 系统 MUST NOT 产出在线模型
- **AND** MUST 返回可识别的不足/未就绪结果

#### Scenario: 首训样本混合且不去桶

- **WHEN** 最近非预约记录分属睡眠、配方奶与母乳
- **THEN** 首训 MUST 使用这些混合记录
- **AND** MUST NOT 先拆成互不可见的预测桶再分别训练

## ADDED Requirements

### Requirement: deliver MUST 权威写入 Pro 数字并通知

`POST /v1/internal/deliver` MUST 校验与 train/infer 相同的内部密钥。接受后 MUST 先保留上一份展示并标更新中或训练中，再学习推理。成功后 MUST 合并预约约定、剥合并根 expect、整表写 Pro 推送键与展示快照、投 `rail=pro` 延时叫醒、Refresh Live Activity，并 PUBLISH `app:predict:pro:notify`。失败 MUST 保持推送键空并保留上一份展示。MUST NOT 改写基础轨键，MUST NOT 对 App 提供 SSE。

#### Scenario: 无密钥拒绝且不写 Redis

- **WHEN** 请求 deliver 缺少有效内部密钥
- **THEN** 系统 MUST 拒绝
- **AND** MUST NOT 改写 Pro Redis 键

#### Scenario: infer 仍不写键

- **WHEN** Go 仅调用 infer 做语音问答
- **THEN** 系统 MUST 返回推理 JSON
- **AND** MUST NOT 因该次 infer 改写 Pro Redis
