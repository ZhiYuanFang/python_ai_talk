# Spec Delta

## ADDED Requirements

### Requirement: Pro 出口 SHALL 覆盖推演开启且模型已给出正时刻的已发生桶

推理成功且模型已就绪时，对 ML 窗内已有真实发生、且所属预测页根卡推演仍开启的今日桶，若模型给出正间隔，系统 MUST 在 Pro `events` 中给出该桶正 `nextAt`。非合并根 MUST 按子桶分别给出。系统 MUST NOT 因该桶样本少于亲和门槛而省略已算出的正 `nextAt`。模型给不出正间隔时 MUST 省略该桶，MUST NOT 用该桶间隔中位数、亲和算法或默认间隔补时刻。窗内从未发生的桶 MUST NOT 编造 `nextAt`。

#### Scenario: 开启且已发生的桶进入 Pro 结果

- **WHEN** 某非预约桶在 ML 窗内已有真实发生，所属根卡推演开启，且模型给出正间隔
- **THEN** deliver 成功后的 Pro `events` MUST 含该桶正 `nextAt`
- **AND** MUST NOT 仅因该桶发生次数少于基础轨亲和门槛而省略

#### Scenario: 非合并子桶分别覆盖

- **WHEN** 营养品根非合并，AD 与 3D 均在窗内发生过且模型均给出正间隔，该根推演开启
- **THEN** Pro `events` MUST 同时含 AD 与 3D 的正 `nextAt`

#### Scenario: 模型给不出正间隔则省略不补

- **WHEN** 某已发生桶的模型间隔非正或间隔头不可用
- **THEN** 系统 MUST 省略该桶
- **AND** MUST NOT 用中位数、亲和或默认间隔写入 Pro `nextAt`

### Requirement: 关闭推演的根 SHALL 从 Pro 待办展示与预警拿掉

系统 MUST 按宝宝读取已存的关闭推演根 `eventId` 集合。deliver 成功写 Pro 键时，MUST 从 pending、展示 `events` 与 `alerts` 中去掉这些根；非合并根 MUST 同时去掉其全部子桶。关闭的预约根 MUST NOT 再被合并进 Pro pending。学习与推理样本 MUST 仍包含这些根的非预约历史。关闭集合缺失或为空时 MUST 视为全部根推演开启。进行中 `activeEtas` MUST NOT 仅因关推演而删除。

#### Scenario: 关闭非合并根拿掉全部子桶

- **WHEN** 用户关闭营养品根推演且该根下 AD、3D 本可给出正 `nextAt`
- **THEN** 随后成功写入的 Pro pending 与展示 `events` MUST NOT 含 AD 或 3D
- **AND** `alerts` MUST NOT 再含这些子桶的告警

#### Scenario: 关闭根仍参与学习

- **WHEN** 某根推演已关闭，随后该宝宝新增一条该根下的非预约记录并 deliver
- **THEN** 系统 MUST 仍用该条做在线学习
- **AND** 写键结果 MUST 仍不含该关闭根

#### Scenario: 重新打开后加回已算出的桶

- **WHEN** 用户重新打开某根推演，且模型对该根下已发生桶给出正间隔
- **THEN** 随后成功 deliver MUST 把该桶正 `nextAt` 写回 Pro pending

## MODIFIED Requirements

### Requirement: 推理结果含结构化节律告警

推理结果 MUST 能为每个有风险的非预约事件附带结构化告警列表。每条 MUST 含 `level`、`eventId`、`code`、`message`。列表 MUST 可按重要性排序，供客户端展示最重要一条与全文。告警 `code` MUST 仅为节律偏离类，至少可出现 `long_gap` 与 `short_gap`。系统 MUST NOT 产出 `code=overdue`，MUST NOT 因当前时间已晚于 `nextAt` 而写入「已超过预计时刻」类预警。关闭推演根上的告警 MUST 在写键前去掉。

#### Scenario: 多条告警可排序

- **WHEN** 推理判定同一宝宝有不少于两条节律告警
- **THEN** 响应 MUST 给出可比较 `level` 的结构化列表
- **AND** MUST NOT 只返回无法拆分的整段自然语言而不带 `eventId`/`code`

#### Scenario: 过期不再出 overdue 预警

- **WHEN** 某开启推演桶的 `nextAt` 已早于当前时间
- **THEN** Pro `alerts` MUST NOT 含该桶 `code=overdue`
- **AND** 若同时存在间隔明显偏离，MAY 仍给出 `long_gap` 或 `short_gap`

### Requirement: deliver MUST 权威写入 Pro 数字并通知

`POST /v1/internal/deliver` MUST 校验与 train/infer 相同的内部密钥。接受后 MUST 先保留上一份展示并标更新中或训练中，再学习推理。成功后 MUST 合并预约约定、剥合并根 expect、按该宝宝关闭推演根集合过滤 pending/`events`/`alerts`、整表写 Pro 推送键与展示快照、投 `rail=pro` 延时叫醒、Refresh Live Activity，并 PUBLISH `app:predict:pro:notify`。失败 MUST 保持推送键空并保留上一份展示。MUST NOT 改写基础轨键，MUST NOT 对 App 提供 SSE。关/开推演触发的 deliver MUST 允许 `mutation=none`，MUST NOT 因此重建模型。

#### Scenario: 无密钥拒绝且不写 Redis

- **WHEN** 请求 deliver 缺少有效内部密钥
- **THEN** 系统 MUST 拒绝
- **AND** MUST NOT 改写 Pro Redis 键

#### Scenario: infer 仍不写键

- **WHEN** Go 仅调用 infer 做语音问答
- **THEN** 系统 MUST 返回推理 JSON
- **AND** MUST NOT 因该次 infer 改写 Pro Redis

#### Scenario: 关推演后的只读重写不重建

- **WHEN** Go 因用户关闭某根推演通知 deliver 且 `mutation=none`
- **THEN** 系统 MUST 用当前模型推理并按关闭集合过滤后写键
- **AND** MUST NOT 仅因这次开关变更重建在线模型
