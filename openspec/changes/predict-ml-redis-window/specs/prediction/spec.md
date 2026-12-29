# Spec Delta

## ADDED Requirements

### Requirement: 训推史 SHALL 来自按宝宝 ML Redis 窗

`python-prediction` 的首训、重建、推理特征和只读门槛计数 MUST 读取该宝宝 Pro/ML 专用 Redis 窗。窗内 MUST 为去掉预约后按发生时刻最近最多 1000 条非预约。系统 MUST NOT 为这些路径翻页拉取 `GET /device/history/api/v2/list`。窗缺失或不可读时 MUST 返回可识别失败或未就绪，MUST NOT 编造样本。

#### Scenario: 首训从窗取最多 1000 条

- **WHEN** 宝宝非预约不少于 30 条、尚无在线模型，且 ML 窗已预热
- **THEN** 首训 MUST 使用窗内最近最多 1000 条非预约
- **AND** MUST NOT 再请求 history `v2/list` 凑样本

#### Scenario: 窗不可读不编造样本

- **WHEN** 训推需要历史但该宝宝 ML 窗缺失或无法解析
- **THEN** 系统 MUST 返回失败或未就绪
- **AND** MUST NOT 用空列表假装已经学过

### Requirement: prediction MUST NOT 持久化历史副本

`python-prediction` MUST NOT 把首训或 CUD 后的历史写成进程外持久副本供下次取史。重部署后 MUST 重新从 ML Redis 窗读取。模型文件仍可按宝宝落盘。

#### Scenario: 重部署后仍从窗取史

- **WHEN** prediction 进程或容器重建后再次对该宝宝训推
- **THEN** 样本 MUST 来自当时的 ML Redis 窗
- **AND** MUST NOT 依赖本机残留的历史缓存文件

## MODIFIED Requirements

### Requirement: python-prediction SHALL 按宝宝在线学习

`python-prediction` MUST 按 `deviceNo` 隔离支持增量更新的模型。首训样本 MUST 为该宝宝去掉预约后按发生时刻最近最多 1000 条非预约历史，MUST 混合各事件，MUST NOT 按预测桶切开训练。预约 MUST NOT 进入学习样本。样本 MUST 从该宝宝 ML Redis 窗读取。`infer`/`train`/`status` MUST NOT 直写 Go Redis。`deliver` 在学习与推理成功后 MUST 权威写入 Pro Redis 键。非预约合计不足 30 条时 MUST NOT 首训。

#### Scenario: 满 30 条用最多 100 条首训

- **WHEN** 宝宝非预约合计不少于 30 条且尚无在线模型
- **THEN** 系统 MUST 用当时最近最多 1000 条非预约完成首训
- **AND** MUST NOT 等待攒满 1000 条才首次训练

#### Scenario: 不足 30 条不首训

- **WHEN** 最近非预约历史少于 30 条
- **THEN** 系统 MUST NOT 产出在线模型
- **AND** MUST 返回可识别的不足/未就绪结果

#### Scenario: 首训样本混合且不去桶

- **WHEN** 最近非预约记录分属睡眠、配方奶与母乳
- **THEN** 首训 MUST 使用这些混合记录
- **AND** MUST NOT 先拆成互不可见的预测桶再分别训练

### Requirement: 新增记录 SHALL 逐条在线学习

已有模型后，每新增一条非预约记录，系统 MUST 对该宝宝模型做增量学习，MUST NOT 再等待新增满 30 条，MUST NOT 因新增路径执行 1000 条硬裁而拒绝学习。学习 MUST 使用 Go 通知中携带的该条记录。推理特征 MUST 可读取当时 ML 窗。学习完成后 MUST 立即用更新后的模型推理并返回本次 Pro 预测。预约新增 MUST NOT 触发间隔模型学习。

#### Scenario: 新增一条立即学习并预测

- **WHEN** 已有在线模型且成功新建一条非预约记录
- **THEN** 系统 MUST 用该条更新模型
- **AND** MUST 用更新后的模型返回本次 `nextAt` 结果
- **AND** MUST NOT 仍用更新前模型作为本次最终预测

#### Scenario: 新增超过 100 条仍继续学习

- **WHEN** 首训后累计新增使见过的非预约记录超过 1000 条
- **THEN** 系统 MUST 继续对新增记录做增量学习
- **AND** MUST NOT 仅因超过 1000 条而停止新增学习

### Requirement: 新增学习后 MUST NOT 再启动后台满额重训

已有在线模型后，每新增非预约记录，系统 MUST 只做增量学习并用更新后的模型完成本次推理。系统 MUST NOT 因距上次训练累计新增达到 30 条或其他固定新增次数，再启动后台整模重训、替换模型或因此改写本次推理结果。首训门槛「非预约合计不少于 30 条」MUST 仍只用于首次产出模型。改删、补记或尚无在线模型时的重建 MUST 仍在当次学习或推理请求内完成。

#### Scenario: 新增一条不启动后台重训

- **WHEN** 已有在线模型且成功新建一条非预约并完成本次增量学习与推理
- **THEN** 本次返回的预测 MUST 来自更新后的在线模型
- **AND** MUST NOT 再启动后台重训

#### Scenario: 累计新增满 30 条仍只增量学习

- **WHEN** 已有在线模型，且距上次首训或重建后又新增满 30 条非预约
- **THEN** 系统 MUST 继续对该批新增做增量学习并立即推理
- **AND** MUST NOT 因满 30 条改为后台整模重训

#### Scenario: 改删仍当次重建

- **WHEN** 用户修改或删除已学习的非预约记录
- **THEN** 系统 MUST 仍在当次请求内按近 1000 条非预约重建并推理
- **AND** MUST NOT 把该重建改成异步后台任务

### Requirement: 改删 SHALL 取近 100 条重建

用户手动修改或删除历史，以及补记导致既有窗口语义变化时，系统 MUST 从 ML Redis 窗读取去掉预约后按发生时刻最近最多 1000 条非预约，重建该宝宝模型，再用重建后的模型推理。重建完成前 MUST NOT 把改删前模型当作本次最终 Pro 预测。系统 MUST NOT 为该次重建翻页拉取 history `v2/list`。

#### Scenario: 修改用量后重建

- **WHEN** 用户把一条已学习的配方奶用量从 120 改为 80
- **THEN** 系统 MUST 按窗内近 1000 条非预约重建模型
- **AND** MUST 用重建后的模型返回预测

#### Scenario: 删除记录后重建

- **WHEN** 用户删除一条已进入模型的非预约记录
- **THEN** 系统 MUST 按窗内近 1000 条非预约重建模型
- **AND** MUST NOT 继续把已删记录当作有效学习事实

### Requirement: 旧版 MLP 在线模型 MUST 作废并按近窗重建

盘上 version 3 及更早的模型文件 MUST NOT 再当作可推理的当前在线模型。该宝宝非预约合计不少于 30 条时，下一次 train、infer 或 deliver MUST 按当时最近最多 1000 条非预约重建当前版本模型后再给出预测。重建完成前 MUST NOT 继续用旧权重输出 `nextAt` 或 expect。

#### Scenario: 部署后旧模型触发重建

- **WHEN** 盘上仍是 version 3 MLP 模型，且该宝宝非预约不少于 30 条，随后发生 train、infer 或 deliver
- **THEN** 系统 MUST 重建当前版本在线模型
- **AND** 成功响应中的 `nextAt` MUST 来自重建后的模型

#### Scenario: 旧模型只读状态未完成

- **WHEN** 盘上仍是 version 3 MLP 模型且只读查询 status
- **THEN** `trained` MUST 为假
- **AND** MUST NOT 把该文件报成当前可用在线模型

### Requirement: 到期后模型文件可保留

某宝宝全部绑定 wx 均无有效 Pro 时，系统 MUST 停止为新的 Pro 读路径依赖其推理结果，但 MAY 保留该宝宝模型文件以便再次开通。再次开通且最近非预约历史仍不少于 30 条时，若盘上已是当前版本在线模型则 MUST 允许复用；若仍是旧版本模型则 MUST 按当时最近最多 1000 条非预约重建。MUST NOT 复用已作废的旧版权重继续推理。该宝宝 ML Redis 窗 MUST 在已无有效 Pro 绑定时删除，再次开通时 MUST 重新预热。

#### Scenario: 再开通可复用模型

- **WHEN** 宝宝曾训过当前版本模型，全部 Pro 到期后又有 wx 重新获得有效 Pro，且最近非预约历史不少于 30 条
- **THEN** 系统 MUST 能再次为该宝宝推理
- **AND** MUST NOT 要求用户手工上传模型文件

#### Scenario: 再开通时旧模型须重建

- **WHEN** 再次开通时盘上仍是 version 3 或更早的模型，且最近非预约历史不少于 30 条
- **THEN** 系统 MUST 按当时最近最多 1000 条非预约重建当前版本模型
- **AND** MUST NOT 直接复用旧权重给出 `nextAt`

### Requirement: 只读状态 SHALL 返回门槛进度

只读状态 MUST 按当下去掉预约后的非预约条数给出门槛进度。进度 MUST 含当前条数与门槛 30。未满时当前条数 MUST 为实际见到的非预约数；已满时 MUST 至少记为 30。读取 ML 窗失败时 MUST NOT 编造条数，且 MUST 标明进度未知。预约记录 MUST NOT 计入门槛。计数 MUST NOT 为该次只读查询翻页拉取 history `v2/list`。

#### Scenario: 不足 30 条给出进度

- **WHEN** 该宝宝当前非预约历史为 18 条且查询成功
- **THEN** 进度 MUST 表明 18/30
- **AND** MUST NOT 把未知或满额冒充为 18

#### Scenario: 满 30 条可记为已满

- **WHEN** 该宝宝当前非预约不少于 30 条且计数在满额后停止
- **THEN** 进度 MUST 表明已满 30
- **AND** MUST NOT 要求必须报出全量非预约总数

#### Scenario: 拉史失败不编造条数

- **WHEN** 只读状态在读取 ML 窗时失败
- **THEN** 进度 MUST 标明未知
- **AND** MUST NOT 返回伪造的当前条数
