# Spec Delta

## ADDED Requirements

### Requirement: python-prediction SHALL 提供只读模型运维状态

`python-prediction` MUST 提供按 `deviceNo` 查询的内部只读状态接口，并 MUST 校验与 train/infer 相同的内部密钥。查询 MUST NOT 训练、MUST NOT 推理、MUST NOT 写入或替换模型文件，MUST NOT 创建该宝宝模型目录。`trained` 为真 MUST 表示盘上存在可加载的 version 3 在线模型。

#### Scenario: 无密钥拒绝

- **WHEN** 状态查询缺少有效内部密钥
- **THEN** prediction MUST 拒绝该请求

#### Scenario: 查询不写盘

- **WHEN** 运维侧按 `deviceNo` 查询尚无模型目录的宝宝
- **THEN** 响应 MUST 表明未完成
- **AND** MUST NOT 因此创建模型文件或目录

### Requirement: 只读状态 SHALL 返回门槛进度

只读状态 MUST 按当下去掉预约后的非预约条数给出门槛进度。进度 MUST 含当前条数与门槛 30。未满时当前条数 MUST 为实际见到的非预约数；已满时 MUST 至少记为 30。拉历史失败时 MUST NOT 编造条数，且 MUST 标明进度未知。预约记录 MUST NOT 计入门槛。

#### Scenario: 不足 30 条给出进度

- **WHEN** 该宝宝当前非预约历史为 18 条且查询成功
- **THEN** 进度 MUST 表明 18/30
- **AND** MUST NOT 把未知或满额冒充为 18

#### Scenario: 满 30 条可记为已满

- **WHEN** 该宝宝当前非预约不少于 30 条且计数在满额后停止
- **THEN** 进度 MUST 表明已满 30
- **AND** MUST NOT 要求必须报出全量非预约总数

#### Scenario: 拉史失败不编造条数

- **WHEN** 只读状态在拉历史时失败
- **THEN** 进度 MUST 标明未知
- **AND** MUST NOT 返回伪造的当前条数

### Requirement: 只读状态 SHALL 返回学习健康

`trained` 为真时，只读状态 MUST 返回学习健康：间隔、用时、用量三类更新次数，最后学到的历史 id 与发生时刻，以及最近成功学习时间。未完成时这些数字 MAY 为 0。健康 MUST 来自当下已发布模型与只读进度，MUST NOT 依赖另存的训练流水。

#### Scenario: 已完成给出健康数字

- **WHEN** 该宝宝已有可用在线模型且查询成功
- **THEN** 响应 MUST 含三类更新次数与最后学到的历史标识
- **AND** MUST 含最近成功学习时间

#### Scenario: 未完成不假装已学

- **WHEN** 该宝宝尚无可用在线模型
- **THEN** 学习健康 MUST NOT 表现为已经完成在线学习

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

- **WHEN** 盘上是旧版按桶模型，或模型文件无法读取
- **THEN** 当下原因 MUST 能区分这两种情况
- **AND** 中文说明 MUST 分别为运维说明尚未换成在线模型，或模型无法读取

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
