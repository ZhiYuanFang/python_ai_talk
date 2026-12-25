# Spec Delta

## MODIFIED Requirements

### Requirement: 推理响应 SHALL 含 expect 与进行中 ETA

推理成功时，非合并且模型有把握的条目 MUST 带与基础待办对齐的 expect 字段。对非合并进行中计时，响应 MUST 含 `activeEtas` 项（`rootEventId`、`leafEventId`、`startAt`，有把握时正 `expectEndAt`）。合并根进行中项 MUST NOT 要求正 `expectEndAt`。单桶输出 MUST 只取决于该宝宝在线模型与当前有效历史，MUST NOT 因单桶样本少而改走亲和回落。

#### Scenario: 非合并推理带 expect

- **WHEN** 非合并睡眠桶推理成功且用时有把握
- **THEN** 该条 MUST 含 `eventId`、正 `nextAt`、`expectKind=duration` 与正 `expectDurationSec`

#### Scenario: 非合并进行中给出预计结束

- **WHEN** 非合并睡眠正在计时且该桶用时预测可用
- **THEN** `activeEtas` MUST 含该进行中项及正 `expectEndAt`

### Requirement: 到期后模型文件可保留

某宝宝全部绑定 wx 均无有效 Pro 时，系统 MUST 停止为新的 Pro 读路径依赖其推理结果，但 MAY 保留该宝宝模型文件以便再次开通。再次开通且最近非预约历史仍不少于 30 条时 MUST 允许复用，或按当时最近最多 100 条非预约重建在线模型。

#### Scenario: 再开通可复用模型

- **WHEN** 宝宝曾训过模型，全部 Pro 到期后又有 wx 重新获得有效 Pro，且最近非预约历史不少于 30 条
- **THEN** 系统 MUST 能再次为该宝宝推理
- **AND** MUST NOT 要求用户手工上传模型文件

## REMOVED Requirements

### Requirement: 骨架期不含预测模型业务 API

**Reason**: Pro 轨改为按宝宝真在线学习并提供训练/推理接口。
**Migration**: 以本 delta 新增的在线学习、新增更新、改删重建与按今日桶推理要求为准；健康检查与独立进程要求保留。

### Requirement: python-prediction SHALL 提供按宝宝训练与推理

**Reason**: 样本窗口与学习方式改为首训最近最多 100 条混合历史，其后新增逐条在线学习。
**Migration**: 以「python-prediction SHALL 按宝宝在线学习」为准。

### Requirement: 首训与增量重训阈值

**Reason**: 取消满 30 条后台重训；改为新增逐条学习、改删重建。
**Migration**: 以「新增记录 SHALL 逐条在线学习」与「改删 SHALL 取近 100 条重建」为准。

### Requirement: python-prediction SHALL 按预测桶训练与推理

**Reason**: 学习不再按 Flutter 预测桶切开；预测桶只约束出口。
**Migration**: 以「学习 SHALL 使用混合历史且出口仍按今日桶」为准。

### Requirement: 非合并桶 SHALL 用机器学习给出用量用时并据此估下次时刻

**Reason**: 不再规定先估用量/用时再估间隔的两段规则；由在线模型根据混合历史给出出口数字。
**Migration**: 以「学习 SHALL 使用混合历史且出口仍按今日桶」为准。

### Requirement: 未达机器学习下限时 SHALL 由 prediction 内亲和算法回落

**Reason**: Pro 轨不再用亲和规则代替机器学习。
**Migration**: 模型未就绪或某桶无法给出时刻时省略该桶或返回未就绪，MUST NOT 用亲和或基础轨冒充 Pro。

### Requirement: 按桶重训仍先推理且不阻塞

**Reason**: 取消满 30 条先推理再后台重训。
**Migration**: 新增当次增量学习后立即用新模型推理；改删当次重建后立即用新模型推理。

## ADDED Requirements

### Requirement: python-prediction SHALL 按宝宝在线学习

`python-prediction` MUST 按 `deviceNo` 隔离支持增量更新的模型。首训样本 MUST 为该宝宝去掉预约后按发生时刻最近最多 100 条非预约历史，MUST 混合各事件，MUST NOT 按预测桶切开训练。预约 MUST NOT 进入学习样本。样本 MUST 经 `GET /device/history/api/v2/list` 的 `page`+`pageSize` 拉取。服务 MUST NOT 直写 Go Redis。非预约合计不足 30 条时 MUST NOT 首训。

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

### Requirement: 新增记录 SHALL 逐条在线学习

已有模型后，每新增一条非预约记录，系统 MUST 对该宝宝模型做增量学习，MUST NOT 再等待新增满 30 条，MUST NOT 因新增路径执行 100 条硬裁而拒绝学习。学习完成后 MUST 立即用更新后的模型推理并返回本次 Pro 预测。预约新增 MUST NOT 触发间隔模型学习。

#### Scenario: 新增一条立即学习并预测

- **WHEN** 已有在线模型且成功新建一条非预约记录
- **THEN** 系统 MUST 用该条更新模型
- **AND** MUST 用更新后的模型返回本次 `nextAt` 结果
- **AND** MUST NOT 仍用更新前模型作为本次最终预测

#### Scenario: 新增超过 100 条仍继续学习

- **WHEN** 首训后累计新增使见过的非预约记录超过 100 条
- **THEN** 系统 MUST 继续对新增记录做增量学习
- **AND** MUST NOT 仅因超过 100 条而停止新增学习

### Requirement: 改删 SHALL 取近 100 条重建

用户手动修改或删除历史，以及补记导致既有窗口语义变化时，系统 MUST 重新拉取去掉预约后按发生时刻最近最多 100 条非预约，重建该宝宝模型，再用重建后的模型推理。重建完成前 MUST NOT 把改删前模型当作本次最终 Pro 预测。

#### Scenario: 修改用量后重建

- **WHEN** 用户把一条已学习的配方奶用量从 120 改为 80
- **THEN** 系统 MUST 按近 100 条非预约重建模型
- **AND** MUST 用重建后的模型返回预测

#### Scenario: 删除记录后重建

- **WHEN** 用户删除一条已进入模型的非预约记录
- **THEN** 系统 MUST 按近 100 条非预约重建模型
- **AND** MUST NOT 继续把已删记录当作有效学习事实

### Requirement: 学习 SHALL 使用混合历史且出口仍按今日桶

学习 MUST 让模型接触混合事件及其用量、用时，MUST NOT 以亲和钟点权重、月龄半衰期、直方图护栏或漏记追赶作为 Pro 预测规则。推理出口 MUST 仍按今日预测桶：`mergePredict=true` 且有子的根只输出根级正 `nextAt`，MUST NOT 挂 `expectKind`、用量或用时；非合并事件在有把握时 MUST 可带 expect。模型 MUST 能在学习中使用合并根下叶子的用量或用时。某桶无法给出正 `nextAt` 时 MUST 省略该桶，MUST NOT 伪造时刻。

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

### Requirement: Pro 未就绪 MUST NOT 亲和冒充

无模型、首训不足或推理失败时，系统 MUST 返回未就绪或空事件列表，MUST NOT 调用亲和算法、Flutter 本地预测或基础轨 Redis 填补 Pro `nextAt`。

#### Scenario: 无模型不回落亲和

- **WHEN** 该宝宝尚无在线模型
- **THEN** 推理 MUST 返回未就绪
- **AND** MUST NOT 输出亲和算出的 Pro `nextAt`
