# Spec Delta

## ADDED Requirements

### Requirement: 在线学习 SHALL 使用可逐条更新的稳定估计器

按宝宝在线学习 MUST 使用支持逐条增量更新的稳定估计器。首训、新增学习与改删重建 MUST 仍走该估计器。系统 MUST NOT 继续用无法在逐条增量下学到历史量级的旧估计器给出 Pro 预测。

#### Scenario: 首训后即可按新估计器推理

- **WHEN** 宝宝非预约不少于 30 条且完成首训
- **THEN** 随后推理 MUST 使用该稳定在线估计器
- **AND** MUST 仍按今日桶返回正 `nextAt`

### Requirement: nextAt SHALL 与该桶已观察间隔同一量级

首训或重建后，若该桶历史间隔明显长于 1 分钟，推理给出的 `nextAt` MUST 与该桶已观察间隔同一量级。系统 MUST NOT 在多个桶上一律给出上次发生时刻之后整 60 秒。

#### Scenario: 常规喂养间隔不再是加一分钟

- **WHEN** 该宝宝睡眠或喂养间隔多为数小时，且在线模型已完成首训或重建并推理成功
- **THEN** 对应桶的 `nextAt` MUST 明显晚于上次发生时刻之后 60 秒
- **AND** MUST NOT 对多个桶一律给出上次发生后整一分钟

### Requirement: 非合并 expect SHALL 与已观察用时用量同一量级

非合并用时、用量在有把握时 MUST 与该宝宝已观察用时、用量同一量级。已观察睡眠用时多为数十分钟到数小时时，MUST NOT 给出个位数秒。已观察配方奶用量多为数十到数百时，MUST NOT 给出个位数用量。

#### Scenario: 睡眠用时不再是个位数秒

- **WHEN** 非合并睡眠已有多条已结束记录，用时多为数十分钟到数小时，且推理成功并带 duration expect
- **THEN** `expectDurationSec` MUST 与这些已观察用时同一量级
- **AND** MUST NOT 给出个位数秒

#### Scenario: 配方奶用量不再是个位数

- **WHEN** 非合并配方奶已有多条用量记录，用量多为数十到数百，且推理成功并带 amount expect
- **THEN** `expectAmount` MUST 与这些已观察用量同一量级
- **AND** MUST NOT 给出个位数用量

### Requirement: 旧版 MLP 在线模型 MUST 作废并按近窗重建

盘上 version 3 及更早的模型文件 MUST NOT 再当作可推理的当前在线模型。该宝宝非预约合计不少于 30 条时，下一次 train、infer 或 deliver MUST 按当时最近最多 100 条非预约重建当前版本模型后再给出预测。重建完成前 MUST NOT 继续用旧权重输出 `nextAt` 或 expect。

#### Scenario: 部署后旧模型触发重建

- **WHEN** 盘上仍是 version 3 MLP 模型，且该宝宝非预约不少于 30 条，随后发生 train、infer 或 deliver
- **THEN** 系统 MUST 重建当前版本在线模型
- **AND** 成功响应中的 `nextAt` MUST 来自重建后的模型

#### Scenario: 旧模型只读状态未完成

- **WHEN** 盘上仍是 version 3 MLP 模型且只读查询 status
- **THEN** `trained` MUST 为假
- **AND** MUST NOT 把该文件报成当前可用在线模型

## MODIFIED Requirements

### Requirement: 学习 SHALL 使用混合历史且出口仍按今日桶

学习 MUST 让模型接触混合事件及其用量、用时，MUST NOT 以亲和钟点权重、月龄半衰期、直方图护栏或漏记追赶作为 Pro 预测规则。推理出口 MUST 仍按今日预测桶：`mergePredict=true` 且有子的根只输出根级正 `nextAt`，MUST NOT 挂 `expectKind`、用量或用时；非合并事件在有把握时 MUST 可带 expect。模型 MUST 能在学习中使用合并根下叶子的用量或用时。某桶无法给出正 `nextAt` 时 MUST 省略该桶，MUST NOT 伪造时刻。`nextAt` MUST 由该桶上次发生时刻加上模型给出的正间隔得到。系统 MUST NOT 把模型给出的不足 60 秒正间隔改写成 60 秒。

#### Scenario: 合并根只出根时刻

- **WHEN** 喂养根为合并预测且推理成功
- **THEN** 该根条目 MUST 含正 `nextAt`
- **AND** MUST NOT 含 `expectKind`、`expectDurationSec` 或 `expectAmount`

#### Scenario: 合并学习仍可见叶子量

- **WHEN** 合并喂养根下存在配方奶用量与母乳时长记录并完成学习
- **THEN** 学习过程 MUST 能使用这些叶子量
- **AND** 出口仍 MUST 只给根级 `nextAt`

#### Scenario: 非合并可带 expect

- **WHEN** 非合并配方奶推理成功且用量有把握
- **THEN** 该条 MUST 含正 `nextAt`、`expectKind=amount` 与正 `expectAmount`

#### Scenario: 不足六十秒的正间隔不得改写成一分钟

- **WHEN** 模型给出的正间隔小于 60 秒
- **THEN** 系统 MUST 按该间隔计算 `nextAt`，或在无法给出可用时刻时省略该桶
- **AND** MUST NOT 把该间隔改写成 60 秒后再输出

### Requirement: 推理响应 SHALL 含 expect 与进行中 ETA

推理成功时，非合并且模型有把握的条目 MUST 带与基础待办对齐的 expect 字段。对非合并进行中计时，响应 MUST 含 `activeEtas` 项（`rootEventId`、`leafEventId`、`startAt`，有把握时正 `expectEndAt`）。合并根进行中项 MUST NOT 要求正 `expectEndAt`。单桶输出 MUST 只取决于该宝宝在线模型与当前有效历史，MUST NOT 因单桶样本少而改走亲和回落。非合并用时、用量 expect MUST 与该宝宝已观察用时、用量同一量级，MUST NOT 用个位数秒或个位数用量充数。进行中 `expectEndAt` MUST 按该用时 expect 计算。

#### Scenario: 非合并推理带 expect

- **WHEN** 非合并睡眠桶推理成功且用时有把握
- **THEN** 该条 MUST 含 `eventId`、正 `nextAt`、`expectKind=duration` 与正 `expectDurationSec`
- **AND** 当已观察睡眠用时多为数十分钟到数小时时，`expectDurationSec` MUST NOT 为个位数秒

#### Scenario: 非合并进行中给出预计结束

- **WHEN** 非合并睡眠正在计时且该桶用时预测可用
- **THEN** `activeEtas` MUST 含该进行中项及正 `expectEndAt`
- **AND** 当已观察睡眠用时多为数十分钟到数小时时，`expectEndAt` MUST NOT 只比 `startAt` 晚个位数秒

### Requirement: 到期后模型文件可保留

某宝宝全部绑定 wx 均无有效 Pro 时，系统 MUST 停止为新的 Pro 读路径依赖其推理结果，但 MAY 保留该宝宝模型文件以便再次开通。再次开通且最近非预约历史仍不少于 30 条时，若盘上已是当前版本在线模型则 MUST 允许复用；若仍是旧版本模型则 MUST 按当时最近最多 100 条非预约重建。MUST NOT 复用已作废的旧版权重继续推理。

#### Scenario: 再开通可复用模型

- **WHEN** 宝宝曾训过当前版本模型，全部 Pro 到期后又有 wx 重新获得有效 Pro，且最近非预约历史不少于 30 条
- **THEN** 系统 MUST 能再次为该宝宝推理
- **AND** MUST NOT 要求用户手工上传模型文件

#### Scenario: 再开通时旧模型须重建

- **WHEN** 再次开通时盘上仍是 version 3 或更早的模型，且最近非预约历史不少于 30 条
- **THEN** 系统 MUST 按当时最近最多 100 条非预约重建当前版本模型
- **AND** MUST NOT 直接复用旧权重给出 `nextAt`

### Requirement: python-prediction SHALL 提供只读模型运维状态

`python-prediction` MUST 提供按 `deviceNo` 查询的内部只读状态接口，并 MUST 校验与 train/infer 相同的内部密钥。查询 MUST NOT 训练、MUST NOT 推理、MUST NOT 写入或替换模型文件，MUST NOT 创建该宝宝模型目录。`trained` 为真 MUST 表示盘上存在可加载的当前版本在线模型。version 3 及更早的文件 MUST NOT 使 `trained` 为真。

#### Scenario: 无密钥拒绝

- **WHEN** 状态查询缺少有效内部密钥
- **THEN** prediction MUST 拒绝该请求

#### Scenario: 查询不写盘

- **WHEN** 运维侧按 `deviceNo` 查询尚无模型目录的宝宝
- **THEN** 响应 MUST 表明未完成
- **AND** MUST NOT 因此创建模型文件或目录

#### Scenario: 旧 MLP 文件不算已完成

- **WHEN** 盘上只有 version 3 MLP 模型文件且只读查询成功
- **THEN** `trained` MUST 为假
- **AND** MUST NOT 因此改写或删除该文件

### Requirement: 只读状态失败原因 SHALL 仅反映当下且给运维中文

只读状态 MUST 同时给出机器码 `reason` 与给运维看的中文说明。失败原因 MUST 只描述本次查询时的当下状态，MUST NOT 把上次 train 或 infer 的异常写入进度文件或供下次查询回放。已完成且无当下失败时，中文说明 MUST 可与失败态区分。

#### Scenario: 未满门槛报样本不足

- **WHEN** 当前非预约少于 30 条且尚无可用在线模型
- **THEN** 当下原因 MUST 表示样本不足并带进度
- **AND** MUST NOT 仅报无模型
- **AND** 中文说明 MUST 让运维看出还差多少条

#### Scenario: 已满门槛仍无模型

- **WHEN** 当前非预约已满 30 条但盘上没有可用在线模型
- **THEN** 当下原因 MUST 表示尚未产出在线模型
- **AND** 中文说明 MUST 为运维可读中文

#### Scenario: 旧模型与损坏模型可区分

- **WHEN** 盘上是旧版按桶模型或已作废的 version 3 MLP 模型，或模型文件无法读取
- **THEN** 当下原因 MUST 能区分旧模型与无法读取
- **AND** 中文说明 MUST 分别为运维说明尚未换成当前在线模型，或模型无法读取

#### Scenario: 不回放上次推理失败

- **WHEN** 上次 train 或 infer 曾失败，但本次查询时模型与门槛均为正常已完成
- **THEN** 状态 MUST 按当下已完成返回
- **AND** MUST NOT 把上次失败文案当作本次失败原因

#### Scenario: 已完成但门槛回落仍保留完成态

- **WHEN** 盘上仍有可用在线模型，但当前非预约已少于 30 条
- **THEN** `trained` MUST 仍为真
- **AND** 进度 MUST 给出当前条数
- **AND** 中文说明 MUST 点明门槛已回落

#### Scenario: 拉史失败仍返回模型当下态

- **WHEN** 盘上模型状态可判定，但本次拉历史失败
- **THEN** 响应 MUST 仍按盘上事实给出 `trained`
- **AND** 中文说明 MUST 说明门槛进度暂时查不到
