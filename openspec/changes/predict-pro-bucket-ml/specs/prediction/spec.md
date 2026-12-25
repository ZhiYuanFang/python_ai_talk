# Spec Delta

## MODIFIED Requirements

### Requirement: speak_predict SHALL answer from Go predict stores by channel

When `target_type` is `predict` (or read with `read_source=predict`), the intent graph SHALL route to a predict speak path (not `speak_history` as primary). For `predict_channel=active` the service MUST load active ETAs via the existing voice internal active-eta GET and match the spoken event. For `predict_channel=next` the service MUST load imminent pending via voice internal GET `GET /voice/internal/api/predict/imminent/pending?deviceNo=` (twin Go) and match by event id. When the request carries a positive `wxId`, both GETs MUST include that `wxId`. talk MUST NOT 仅因 Pro 权益自行改轨。无 `wxId` MUST 读基础轨。选用 Pro 且 Go 返回空待办时，talk MUST NOT 改拉基础轨填补。预约事件 MUST 仍走 appointment-next。选用 Pro 时，匹配到的 Pro 条目若含预计时长、预计用量或正 `expectEndAt`，播报 MUST 使用这些 Pro 格子，MUST NOT 改用基础轨同名字段。

预测问答 MUST 按通道读 Go；带正 `wxId` 时 MUST 传给 Go；Pro 空待办 MUST NOT 用基础时刻冒充；选用 Pro 时 expect 格子 MUST 来自 Pro 轨。

#### Scenario: Active remain before deadline

- **WHEN** `predict_channel=active`、`time_answer=remain`、匹配到 `expectEndAt` 且当前时间未晚于该锚点
- **THEN** 对用户文案 MUST 表达剩余时长语义（相对时间）

#### Scenario: Remain overdue copy

- **WHEN** `time_answer=remain` 且当前时间严格晚于所用锚点（`expectEndAt` 或 `nextAt`）且走 Go 模板路径
- **THEN** 文案 MUST 含「已经过了预计时间」

#### Scenario: Clock answer

- **WHEN** `time_answer=clock` 且 Go 锚点有效
- **THEN** 文案 MUST 含「预计约」与墙钟时刻语义（HH:mm）

#### Scenario: Go miss enters algorithm fallback

- **WHEN** 对应 channel 的 GET 失败或无匹配项且事件非仅依赖预约约定失败
- **THEN** 系统 MUST 进入本地算法（及语境史 + LLM）兜底路径
- **AND** MUST NOT 仅因缺失 Go 预测数据而输出「上一次」加「用时」类查史完成句
- **AND** MUST NOT 在仍可跑算法兜底时仅以「暂时估不准」结束（样本不足等算法降级除外）

#### Scenario: 选用 Pro 的 wx 读 Pro 锚点

- **WHEN** 预测问答请求带正 `wxId`，Go 因该 wx 当前选用为 Pro 且权益有效而返回 Pro 轨 `nextAt`
- **THEN** 播报 MUST 使用该 Pro 锚点
- **AND** MUST NOT 改用基础轨同一事件的 `nextAt`

#### Scenario: 有 Pro 权益但未选用仍读基础轨

- **WHEN** 请求带正 `wxId`，该 wx 持有有效 Pro，但 Go 按已存选用返回基础轨 `nextAt`
- **THEN** 播报 MUST 使用该基础轨锚点
- **AND** talk MUST NOT 因 catalog 已开通而改用 Pro 时刻

#### Scenario: 选用 Pro 但 Pro 待办为空

- **WHEN** 请求带正 `wxId`，Go 因该 wx 当前选用为 Pro 返回空 imminent 列表
- **THEN** talk MUST NOT 改请求不带 `wxId` 的基础轨 GET 来填补该次播报
- **AND** MUST 按既有空结果/算法兜底路径处理，且 MUST NOT 把基础 `nextAt` 说成 Pro 预测

#### Scenario: 选用 Pro 时进行中结束来自 Pro ETA

- **WHEN** 请求带正 `wxId` 且该 wx 当前选用为 Pro，active-eta 命中项含正 `expectEndAt`
- **THEN** 剩余时长播报 MUST 使用该 Pro `expectEndAt`
- **AND** MUST NOT 改读基础 active-eta

### Requirement: 预测先读 Go 的本轮格子

当预测通道为 `next` 或 `active`，且不是预约事件时，系统 MUST 先请求 Go：`next` 使用 imminent/pending，`active` 使用 active-eta。系统 MUST 按事件 id 匹配条目，并只读取本轮格子对应的数：何时用 `nextAt` 或 `expectEndAt`，用时用预计时长，用量用预计用量。该格有有效数字时，系统 MUST 用这个数播报，且 MUST NOT 再拉取近 7 日历史。请求带正 `wxId` 时，Go 读 MUST 带该 `wxId`，以便命中该 wx 当前已存选用轨的格子。talk MUST NOT 自行按 Pro 权益选轨。选用 Pro 且该轨格子为空时，MUST NOT 改读基础轨格子。预约事件 MUST 仍走约定接口。

#### Scenario: 这次要睡多久命中预计时长

- **WHEN** 用户说「这次要睡多久」，通道为 `next`，且 imminent 中睡眠条目带有预计时长
- **THEN** 系统用该预计时长回答，且不调用近 7 日间隔算法

#### Scenario: 何时仍用模板

- **WHEN** 用户问下一次何时，且 Go 返回了 `nextAt` 或 `expectEndAt`
- **THEN** 系统仍用现有时间点模板播报

#### Scenario: 选用 Pro 时格子来自 Pro 轨

- **WHEN** 请求 `wxId` 对应 wx 当前选用 Pro，且 Pro imminent 条目含预计时长
- **THEN** 用时回答 MUST 使用该 Pro 预计时长
- **AND** MUST NOT 改读基础轨时长

### Requirement: Go 这一格没有时走间隔算法

Go 接口失败、没有匹配条目，或匹配条目上没有本轮格子的数时，系统 MUST 使用现有近 7 日间隔算法。系统 MUST NOT 用同一条上另一种数代替所问的格子。预约事件 MUST 仍走约定接口。当请求带正 `wxId` 且 Go 已按该 wx 选用返回 Pro 轨时，若 Pro 格子缺少所问的数，系统 MUST NOT 改读基础轨格子；近 7 日兜底结果 MUST NOT 被说成 Pro 机器学习预测。

#### Scenario: 没有预计时长

- **WHEN** imminent 对上了睡眠，但该条目没有预计时长
- **THEN** 系统改走近 7 日间隔算法

#### Scenario: 还要多久不念总时长

- **WHEN** 用户问「还要多久」且 Go 给出了结束时间
- **THEN** 系统按剩余时间播报，不用预计总时长替换

#### Scenario: 选用 Pro 且 Pro 用时格为空

- **WHEN** 请求带正 `wxId`，Go 按选用返回 Pro imminent，该条无预计时长，用户问这次要睡多久
- **THEN** 系统 MUST NOT 改读基础轨预计时长
- **AND** MUST NOT 把随后近 7 日结果称为 Pro 预测

## ADDED Requirements

### Requirement: python-prediction SHALL 按预测桶训练与推理

`python-prediction` MUST 按宝宝隔离模型。学习单元 MUST 与 Flutter 预测桶一致：根事件 `mergePredict=true` 且确有直接子时，该根下非预约记录并入根桶；否则按记录自身事件分桶。每个非预约桶的训练与推理 MUST 使用该桶按发生时刻最近至多 30 条；不足 30 条 MUST 有多少用多少。预约记录 MUST NOT 进入这些桶。更早记录 MUST NOT 进入该桶该次训推。样本 MUST 经 `GET /device/history/api/v2/list` 的 `page`+`pageSize` 拉取，MUST NOT 用单次 `limit` 或 filter 的 500 上限当全量源。服务 MUST NOT 直写 Go Redis。

#### Scenario: 合并根并桶学习

- **WHEN** 喂养根 `mergePredict=true` 且子记录分属配方奶与母乳
- **THEN** 该次训推 MUST 把这些子记录视为同一根桶
- **AND** MUST NOT 再为这些子事件分别输出间隔 `nextAt`

#### Scenario: 非合并按叶子分桶

- **WHEN** 某根 `mergePredict=false` 且叶子 A、B 各有记录
- **THEN** A 与 B MUST 各自使用本叶子最近至多 30 条训推

#### Scenario: 桶内不足 30 条仍可用已有样本

- **WHEN** 某非预约桶只有 12 条记录且已达机器学习下限
- **THEN** 该桶 MUST 用这 12 条学习或推理
- **AND** MUST NOT 因未满 30 条拒绝该桶

#### Scenario: 超过 30 条只取该桶最近

- **WHEN** 某桶非预约记录多于 30 条
- **THEN** 该次训推 MUST 只用该桶按发生时刻最新的 30 条

### Requirement: 非合并桶 SHALL 用机器学习给出用量用时并据此估下次时刻

非合并非预约桶在达到机器学习下限时，`time` 类 MUST 由该桶模型给出预计用时，`number` 类 MUST 给出预计用量与单位，`one` 类 MUST NOT 编造用量或用时。该桶 `nextAt` MUST 结合用量或用时维度动态评估，MUST NOT 只按发生间隔估算。合并根 MUST 只输出根级 `nextAt`，MUST NOT 附带 `expectKind`、用量或用时。预约事件 MUST NOT 由间隔模型编造 `nextAt`。

#### Scenario: 睡眠桶给出用时并影响下次时刻

- **WHEN** 非合并睡眠桶样本达到机器学习下限并完成推理
- **THEN** 响应 MUST 含该桶正 `nextAt` 与 `expectKind=duration` 及正 `expectDurationSec`
- **AND** 该 `nextAt` MUST 已结合用时维度，MUST NOT 仅为间隔外推

#### Scenario: 配方奶桶给出用量

- **WHEN** 非合并配方奶桶样本达到机器学习下限并完成推理
- **THEN** 响应 MUST 含 `expectKind=amount`、正 `expectAmount` 与单位（有则）

#### Scenario: 合并根不挂 expect

- **WHEN** 喂养根为合并预测且推理成功
- **THEN** 该根条目 MUST 含正 `nextAt`
- **AND** MUST NOT 含 `expectKind`、`expectDurationSec` 或 `expectAmount`

### Requirement: 未达机器学习下限时 SHALL 由 prediction 内亲和算法回落

某桶达不到该输出所需的机器学习最基础数据量时，`python-prediction` MUST 使用本服务内自写、对齐当前 Flutter 亲和算法的回落，对该桶同一窗口（最近至多 30 条）推理。回落结果 MUST 仍作为 Pro 推理响应返回。服务 MUST NOT 调用 Flutter 进程，MUST NOT 读取基础轨 Redis 或 App 本地预测来填 Pro。亲和亦无法给出 `nextAt` 时，该桶 MUST 省略，MUST NOT 伪造时刻。

#### Scenario: 样本不够机器学习则亲和回落

- **WHEN** 某非合并桶记录不足以拟合机器学习，但足以跑亲和
- **THEN** 该桶 `nextAt` 与有把握的 expect MUST 来自 prediction 内亲和回落
- **AND** 对外响应 MUST 仍是 prediction 的 Pro 结果

#### Scenario: 回落不用近 7 日另开窗口

- **WHEN** 某桶亲和回落发生
- **THEN** 回落样本 MUST 仍为该桶最近至多 30 条
- **AND** MUST NOT 改用跨事件混合 30 条或近 7 个自然日作为该次回落窗

### Requirement: 推理响应 SHALL 含 expect 与进行中 ETA

推理成功时，非合并且有把握的条目 MUST 带与基础待办对齐的 expect 字段。对非合并进行中计时，响应 MUST 含 `activeEtas` 项（`rootEventId`、`leafEventId`、`startAt`，有把握时正 `expectEndAt`）。合并根进行中项 MUST NOT 要求正 `expectEndAt`。无模型且开通门槛用的宝宝非预约合计仍可用于首训编排，但单桶输出只取决于该桶样本与模型或亲和回落。

#### Scenario: 非合并推理带 expect

- **WHEN** 非合并睡眠桶推理成功且用时有把握
- **THEN** 该条 MUST 含 `eventId`、正 `nextAt`、`expectKind=duration` 与正 `expectDurationSec`

#### Scenario: 非合并进行中给出预计结束

- **WHEN** 非合并睡眠正在计时且该桶用时预测可用
- **THEN** `activeEtas` MUST 含该进行中项及正 `expectEndAt`

### Requirement: 按桶重训仍先推理且不阻塞

宝宝非预约合计不少于 30 条时允许首训。其后 CUD MUST 立即按各桶当时最近至多 30 条推理。距上次成功训练又新增满 30 条非预约时 MUST 后台静默重训，MUST NOT 阻塞该次推理。修改或删除 MUST 立即推理但不计新增。重训成功后 MUST NOT 仅因此再次推理。同一宝宝 MUST NOT 同时跑两趟增量重训。

#### Scenario: 满 30 条新增先推理再重训

- **WHEN** 距上次成功训练新增非预约达到 30 条
- **THEN** 系统 MUST 立即返回该次按桶推理结果
- **AND** MUST 同时启动后台重训且 MUST NOT 等待重训结束
