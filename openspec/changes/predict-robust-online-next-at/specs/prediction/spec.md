# Spec Delta

## ADDED Requirements

### Requirement: 混合尺度特征下时刻头 SHALL 仍给出历史量级时刻

首训或重建后，在线时刻头 MUST 在现有混合特征与夜间维上给出可还原为 unix 秒的未来 `nextAt`。特征中同时存在接近 0 到 1 的钟点维、按小时计的间隔与已过时长，以及偶发跨很多天的间隔时，系统 MUST NOT 把时刻头训成非 unix 秒量级，MUST NOT 因此对全部已发生非预约桶一律省略。给不出合法未来时刻的桶 MUST 省略，MUST NOT 用中位数、亲和、默认间隔或截断爆炸值补时刻。

#### Scenario: 含跨天长间隔的窗重建后仍给出 unix 秒时刻

- **WHEN** 该宝宝 ML 窗内时刻已是 unix 秒，且至少一桶相邻发生间隔达到数十天，随后完成当前版本首训或重建并推理成功
- **THEN** 成功响应 MUST 含至少一个已发生非预约桶的正 `nextAt`
- **AND** 这些 `nextAt` MUST 为与该桶 `lastStart` 同一量级的 unix 秒
- **AND** MUST NOT 对全部已发生非预约桶一律省略

#### Scenario: 爆炸偏移不得补点

- **WHEN** 某桶时刻头给出的值无法还原为晚于当前时刻的 unix 秒
- **THEN** 系统 MUST 省略该桶
- **AND** MUST NOT 用中位数、亲和、默认间隔或截断后的数字写入该桶 `nextAt`

### Requirement: version 6 在线模型 MUST 作废并按近窗重建

估计器行为变更后，盘上 version 6 及更早的模型文件 MUST NOT 再当作可推理的当前在线模型。该宝宝非预约合计不少于 30 条时，下一次 train、infer 或 deliver MUST 按当时最近最多 1000 条非预约重建当前版本模型后再给出预测。重建完成前 MUST NOT 继续用旧权重输出 `nextAt` 或 expect。只读 status MUST NOT 把 version 6 文件报成已完成。

#### Scenario: 部署后 version 6 触发重建

- **WHEN** 盘上仍是 version 6 在线模型，且该宝宝非预约不少于 30 条，随后发生 train、infer 或 deliver
- **THEN** 系统 MUST 重建当前版本在线模型
- **AND** 成功响应中的 `nextAt` MUST 来自重建后的模型
- **AND** 这些 `nextAt` MUST 为 unix 秒

#### Scenario: version 6 只读状态未完成

- **WHEN** 盘上仍是 version 6 在线模型且只读查询 status
- **THEN** `trained` MUST 为假
- **AND** 当下原因 MUST 能识别为旧模型
- **AND** MUST NOT 因此改写或删除该文件

## MODIFIED Requirements

### Requirement: 在线学习 SHALL 使用可逐条更新的稳定估计器

按宝宝在线学习 MUST 使用支持逐条增量更新的稳定估计器。首训、新增学习与改删重建 MUST 仍走该估计器。系统 MUST NOT 继续用无法在逐条增量下学到历史量级的旧估计器给出 Pro 预测。该估计器 MUST 在现有混合特征与夜间维上保持稳定：出现按小时计的间隔、已过时长或偶发跨很多天的间隔时，首训或重建后仍 MUST 学到与该宝宝历史同一量级的时刻、用时与用量。

#### Scenario: 首训后即可按新估计器推理

- **WHEN** 宝宝非预约不少于 30 条且完成首训
- **THEN** 随后推理 MUST 使用该稳定在线估计器
- **AND** MUST 仍按今日桶返回正 `nextAt`

#### Scenario: 偶发长间隔后仍按稳定估计器出数

- **WHEN** 该宝宝混合窗含偶发跨很多天的间隔，且已完成当前版本首训或重建
- **THEN** 随后推理 MUST 仍使用该稳定在线估计器
- **AND** MUST 对仍能给出未来时刻的已发生桶返回正 `nextAt`

### Requirement: nextAt SHALL 与该桶已观察间隔同一量级

首训或重建后，若该桶历史相邻发生间隔明显长于 1 分钟，推理给出的 `nextAt` MUST 与该桶已观察节律同一量级。系统 MUST NOT 在多个桶上一律给出当前时刻之后整 60 秒。系统 MUST NOT 因时刻头爆炸而对多个已发生桶一律省略，也 MUST NOT 给出比 `lastStart` 多数个数量级的 `nextAt`。

#### Scenario: 常规喂养间隔不再是加一分钟

- **WHEN** 该宝宝睡眠或喂养间隔多为数小时，且在线模型已完成首训或重建并推理成功
- **THEN** 对应桶的 `nextAt` MUST 明显晚于当前时刻之后 60 秒
- **AND** MUST NOT 对多个桶一律给出当前时刻之后整一分钟

#### Scenario: 重建后喂养睡眠桶重新出现

- **WHEN** 该宝宝喂养或睡眠间隔多为数小时，当前版本模型已按秒级 ML 窗重建并推理成功
- **THEN** 对应已发生桶 MUST 给出与该节律同一量级的 unix 秒 `nextAt`
- **AND** MUST NOT 只留下预约项而没有任何机器学习桶

### Requirement: python-prediction SHALL 提供只读模型运维状态

`python-prediction` MUST 提供按 `deviceNo` 查询的内部只读状态接口，并 MUST 校验与 train/infer 相同的内部密钥。查询 MUST NOT 训练、MUST NOT 推理、MUST NOT 写入或替换模型文件，MUST NOT 创建该宝宝模型目录。`trained` 为真 MUST 表示盘上存在可加载的当前版本在线模型。version 6 及更早的文件 MUST NOT 使 `trained` 为真。

#### Scenario: 无密钥拒绝

- **WHEN** 状态查询缺少有效内部密钥
- **THEN** prediction MUST 拒绝该请求

#### Scenario: 查询不写盘

- **WHEN** 运维侧按 `deviceNo` 查询尚无模型目录的宝宝
- **THEN** 响应 MUST 表明未完成
- **AND** MUST NOT 因此创建模型文件或目录

#### Scenario: 旧 MLP 文件不算已完成

- **WHEN** 盘上只有 version 6 或更早的在线模型文件且只读查询成功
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

- **WHEN** 盘上是 version 6 或更早的在线模型，或模型文件无法读取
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
