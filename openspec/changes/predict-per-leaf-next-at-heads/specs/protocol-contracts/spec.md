# Spec Delta

## ADDED Requirements

### Requirement: prediction 按叶时刻头内部契约

infer 与 deliver 成功时，每条带正 `nextAt` 的非预约叶 MUST 能解析出该叶自己的 unix 秒时刻。该 `nextAt` MUST 等于该叶时刻头直接给出的完整时刻。系统 MUST NOT 要求调用方区分共享时刻头或按叶时刻头。Go 与客户端 MUST 仍按既有叶子 `nextAt` 字段读取，MUST NOT 因时刻头按叶分开而改展示字段。

#### Scenario: 成功叶子可解析该叶自己的时刻

- **WHEN** infer 或 deliver 成功且配方奶与睡眠都带正 `nextAt`
- **THEN** 两条 MUST 都能解析出各自的 unix 秒 `nextAt`
- **AND** 每条 `nextAt` MUST 等于该叶时刻头直接给出的完整时刻
- **AND** MUST NOT 要求响应另带共享时刻头字段

#### Scenario: 旧客户端仍可读叶子时刻

- **WHEN** 调用方只读取既有叶子 `eventId`、`nextAt` 与 `lastStart`
- **THEN** 这些字段 MUST 仍存在且语义与既有叶子出口一致
- **AND** MUST NOT 因按叶时刻头而要求调用方先升级才能读取 `nextAt`

## MODIFIED Requirements

### Requirement: prediction 在线学习内部契约

Go 调用 prediction 学习或推理 MUST 携带 `deviceNo`，并 MUST 区分新增、改删/补记与只读推理。成功响应 MUST 含叶子级 unix 秒 `nextAt`，且 MUST 等于该叶自己的时刻头直接给出的完整时刻。有子时每个能给出正时刻的叶子 MUST 各一条并带 `rootEventId`。某叶给不出合法时刻时 MUST 省略该叶，MUST NOT 借用其它叶时刻头。Python MUST NOT 写 Pro Redis。CUD 失败时 Pro Redis MUST 保持空，MUST NOT 用基础轨回填。成功响应 MUST NOT 再用 `medianSec` 解释 `nextAt` 或生成告警。

#### Scenario: 新增通知走增量学习

- **WHEN** Go 通知某宝宝新建一条非预约并请求更新预测
- **THEN** 请求 MUST 能识别为新增
- **AND** 请求 MUST 含该条 `historyId`、`eventId`、用量或用时所需字段与起止时刻
- **AND** 成功响应 MUST 能解析出按叶给出的 `nextAt` 列表
- **AND** 成功响应 MUST NOT 表示已启动后台重训

#### Scenario: 改删通知走重建

- **WHEN** Go 通知某宝宝修改或删除历史并请求更新预测
- **THEN** 请求 MUST 能识别为改删或补记
- **AND** MUST NOT 被当成仅新增一条的增量学习

#### Scenario: CUD 后推理失败保持空待办

- **WHEN** CUD 已清空 Pro imminent，随后 prediction 推理 HTTP 失败
- **THEN** Go MUST NOT 用基础轨列表写入 Pro 键

#### Scenario: 推理结束后不再回调重训完成

- **WHEN** prediction 完成一次成功的新增重建与推理
- **THEN** prediction MUST NOT 再向 voice 发送重训完成回调

#### Scenario: 成功响应不再给出加一分钟占位

- **WHEN** 该宝宝喂养或睡眠相邻发生多为数小时，且 infer 或 deliver 后的成功预测可读
- **THEN** 对应叶的 `nextAt` MUST 明显晚于该叶 `lastStart` 之后 60 秒
- **AND** 叶子 expect 若存在，MUST NOT 为个位数秒或个位数用量

#### Scenario: 成功 alerts 不含 overdue

- **WHEN** infer 或 deliver 成功且返回 `alerts`
- **THEN** 列表中 MUST NOT 出现 `code=overdue`
- **AND** MUST NOT 出现 `code=long_gap` 或 `code=short_gap`

#### Scenario: 成功响应不写 Pro 键

- **WHEN** infer 或 deliver 学习推理成功
- **THEN** 响应 MUST 能解析出直接给出的 unix 秒 `nextAt`
- **AND** Python MUST NOT 因该次成功改写 Pro Redis

#### Scenario: 关推演取数为只读

- **WHEN** Go 因关推演向 prediction 取数
- **THEN** 请求 MUST 使用 `mutation=none`
- **AND** MUST NOT 把旧权重视为已吸收新的历史记录

#### Scenario: 成功 nextAt 与 startTime 同量级

- **WHEN** infer 或 deliver 成功且某非预约叶带正 `nextAt` 与 `lastStart`
- **THEN** 二者 MUST 同为与历史 `startTime` 相同量级的 unix 秒
- **AND** MUST NOT 出现比 `lastStart` 多数个数量级的 `nextAt`

#### Scenario: 重建后成功响应重新带上机器学习时刻

- **WHEN** 该宝宝非预约不少于 30 条，当前版本模型已按秒级 ML 窗重建，且至少一叶已发生非预约仍能给出晚于其 `lastStart` 的时刻
- **THEN** infer 或 deliver 成功响应 MUST 含该叶与 `startTime` 同量级的 unix 秒 `nextAt`
- **AND** MUST NOT 因时刻头爆炸返回空的非预约 `events` 列表

#### Scenario: 有子根带出胜出子

- **WHEN** 喂养根下配方奶与母乳都能给出晚于各自 `lastStart` 的时刻，且 infer 或 deliver 成功
- **THEN** 成功响应 MUST 分别含配方奶与母乳的叶子结果
- **AND** 每条 MUST 含对应 `rootEventId`
- **AND** 每条 `nextAt` MUST 等于该叶自己的时刻头给出的时刻
- **AND** MUST NOT 再把有子根收成只含一个胜出子的一条

### Requirement: prediction 只读状态内部契约

Go 调用 prediction 只读状态 MUST 携带 `deviceNo` 与内部密钥。成功响应 MUST 含 `trained`、`reason`、`trainedAt`、`version`，并 MUST 含门槛进度、学习健康与中文 `message`。进度 MUST 能区分当前条数已知与未知。健康 MUST 至少能读出三类学习头更新次数与最后学到的历史标识。间隔更新次数 MUST 为各叶时刻头样本数之和。Go MUST NOT 用 train 或 infer 探活。

#### Scenario: 状态成功可解析进度与中文

- **WHEN** Go 携带内部密钥查询某宝宝只读状态且 HTTP 成功
- **THEN** 响应 MUST 能解析出 `trained`、门槛进度与中文 `message`
- **AND** `trained` 为真时 MUST 能解析出学习健康字段
- **AND** 间隔更新次数 MUST 能按各叶时刻头样本数之和解析

#### Scenario: 旧字段保持兼容

- **WHEN** 调用方只读取 `trained`、`reason`、`trainedAt`、`version`
- **THEN** 这些字段 MUST 仍存在且语义与既有只读状态一致
- **AND** 新增字段 MUST NOT 要求调用方先升级才能判断是否已有可用模型

#### Scenario: 进度未知不得当 0 条

- **WHEN** 只读状态因拉历史失败而无法计数
- **THEN** 契约 MUST 能区分「未知」与「0 条」
- **AND** `message` MUST 为中文并说明进度暂时查不到
