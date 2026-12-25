# Spec Delta

## MODIFIED Requirements

### Requirement: speak_predict SHALL answer from Go predict stores by channel

When `target_type` is `predict` (or read with `read_source=predict`), the intent graph SHALL route to a predict speak path (not `speak_history` as primary). For `predict_channel=active` the service MUST load active ETAs via the existing voice internal active-eta GET and match the spoken event. For `predict_channel=next` the service MUST load imminent pending via voice internal GET `GET /voice/internal/api/predict/imminent/pending?deviceNo=` (twin Go) and match by event id. When the request carries a positive `wxId`, both GETs MUST include that `wxId`. talk MUST NOT 仅因 Pro 权益自行改轨。无 `wxId` MUST 读基础轨。选用 Pro 且 Go 返回空待办时，talk MUST NOT 改拉基础轨填补。预约事件 MUST 仍走 appointment-next。

预测问答 MUST 按通道读 Go；带正 `wxId` 时 MUST 传给 Go，由已存选用选轨；MUST NOT 因开通 Pro 自行改读 Pro 轨；Pro 空待办 MUST NOT 用基础时刻冒充。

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

## REMOVED Requirements

### Requirement: 骨架期不含预测模型业务 API

**Reason**: Pro 轨需要 `python-prediction` 提供按宝宝的训练与推理接口。
**Migration**: 以本 delta 中「python-prediction SHALL 提供按宝宝训练与推理」等 ADDED 要求为准；健康检查与独立进程要求保留。

## ADDED Requirements

### Requirement: python-prediction SHALL 提供按宝宝训练与推理

`python-prediction` MUST 提供供 Go 调用的内部训练与推理接口。训练与模型文件 MUST 按 `deviceNo`（宝宝）隔离。训练与推理样本 MUST 取该宝宝按发生时刻新到旧的最近 30 条非预约历史，并 MUST 排除预约事件（`isAppointment=true`）。样本 MUST 经既有 history 列表接口拉取，优先 `GET /device/history/api/v2/list` 的 `page`+`pageSize` 分页；MUST NOT 依赖 filter 接口的 500 条上限作为全量样本源；MUST NOT 用单次 `limit` 当作全量源。列表行不含预约标志时，MUST 经事件目录解析。预约事件 MUST NOT 进入间隔模型的训练或推理样本。更早的非预约记录 MUST NOT 进入该次训练或推理样本。服务 MUST NOT 直写 Go Redis。

#### Scenario: 按宝宝推理返回下次时刻

- **WHEN** Go 对某 `deviceNo` 请求推理且该宝宝已有可用模型
- **THEN** 响应 MUST 含非预约事件的 `eventId` 与正 `nextAt`（unix 秒）
- **AND** MUST NOT 为预约事件用间隔模型编造 `nextAt`

#### Scenario: 无模型可降级

- **WHEN** 该宝宝尚无模型文件且样本不足以首训
- **THEN** 推理 MUST 返回可识别的不足/未就绪结果
- **AND** MUST NOT 伪造 Pro `nextAt`

#### Scenario: 超过最近 30 条的记录不进样本

- **WHEN** 宝宝非预约历史多于 30 条
- **THEN** 该次训练/推理样本 MUST 仅为按发生时刻最新的 30 条非预约
- **AND** MUST NOT 包含更早的非预约记录

### Requirement: 首训与增量重训阈值

当某宝宝首次出现有效 Pro 绑定，且最近非预约历史不少于 30 条时，系统 MUST 立即按当时最近 30 条非预约首训；首训完成前 MUST NOT 用间隔模型给出 Pro `nextAt`。不足 30 条时 MUST 拒绝首训。此后历史 CUD MUST 用当前已发布模型按当时最近 30 条非预约推理返回新的 Pro 预测；MUST NOT 等待增量重训完成才推理。距上次成功训练又新增满 30 条非预约时，系统 MUST 在返回本次推理结果的同时启动该宝宝的后台静默重训；重训 MUST NOT 阻塞该次推理，也 MUST NOT 阻塞日常 history 写入。新增计数 MUST 只计新建的非预约记录；修改或删除 MUST 仍立即推理，但 MUST NOT 计入该新增。重训 MUST 写入旁路文件，成功后 MUST 原子替换当前模型。重训成功后 MUST NOT 仅因重训完成而再次推理。新模型 MUST 在下一次推理时生效。重训失败 MUST 保留当前模型，并 MUST 保持新增样本计数以便后续再试。同一宝宝 MUST NOT 同时运行两趟增量重训。推理 MUST 只加载当前已发布模型。

#### Scenario: 开通且满 30 条立即首训

- **WHEN** 某宝宝首次有有效 Pro wx，且最近非预约历史不少于 30 条
- **THEN** 系统 MUST 按当时最近 30 条非预约完成首训并产出可推理模型
- **AND** MUST NOT 等待再攒满下一批 30 条才首次训练

#### Scenario: 不足 30 条不首训

- **WHEN** 最近非预约历史少于 30 条
- **THEN** 系统 MUST NOT 产出间隔模型
- **AND** MUST 返回可识别的不足/未就绪结果

#### Scenario: 未满 30 条新增仍推理

- **WHEN** 已有模型，CUD 后距上次成功训练新增非预约样本为 1～29 条
- **THEN** 系统 MUST 用现有模型按当时最近 30 条非预约推理并返回新的 Pro 预测
- **AND** MUST NOT 因未满 30 条新增而拒绝推理

#### Scenario: 满 30 条新增先推理再后台重训

- **WHEN** 距上次成功训练新增非预约样本达到 30 条
- **THEN** 系统 MUST 立即用当前已发布模型按当时最近 30 条非预约推理并返回新的 Pro 预测
- **AND** MUST 同时启动该宝宝后台静默重训
- **AND** MUST NOT 等待该次重训结束才返回推理结果

#### Scenario: 重训完成不立刻再推理

- **WHEN** 满 30 条新增触发的后台重训成功并已替换当前模型
- **THEN** 系统 MUST NOT 仅因此再次推理
- **AND** 下一次推理 MUST 使用替换后的新模型

#### Scenario: 重训失败保留旧模型

- **WHEN** 后台重训失败
- **THEN** 系统 MUST 继续用重训前的当前模型推理
- **AND** MUST 保持新增样本计数以便后续再试重训

### Requirement: 推理结果含结构化节律告警

推理结果 MUST 能为每个有风险的非预约事件附带结构化告警列表。每条 MUST 含 `level`、`eventId`、`code`、`message`。列表 MUST 可按重要性排序，供客户端展示最重要一条与全文。

#### Scenario: 多条告警可排序

- **WHEN** 推理判定同一宝宝有不少于两条节律告警
- **THEN** 响应 MUST 给出可比较 `level` 的结构化列表
- **AND** MUST NOT 只返回无法拆分的整段自然语言而不带 `eventId`/`code`

### Requirement: 到期后模型文件可保留

某宝宝全部绑定 wx 均无有效 Pro 时，系统 MUST 停止为新的 Pro 读路径依赖其推理结果，但 MAY 保留该宝宝模型文件以便再次开通。再次开通且最近非预约历史仍不少于 30 条时 MUST 允许复用或按当时最近 30 条重训。

#### Scenario: 再开通可复用模型

- **WHEN** 宝宝曾训过模型，全部 Pro 到期后又有 wx 重新获得有效 Pro，且最近非预约历史不少于 30 条
- **THEN** 系统 MUST 能再次为该宝宝推理
- **AND** MUST NOT 要求用户手工上传模型文件
