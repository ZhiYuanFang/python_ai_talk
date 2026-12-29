# Spec Delta

## ADDED Requirements

### Requirement: 时刻头 SHALL 直接学习下一次完整时刻

按宝宝在线学习 MUST 让时刻头直接学习该桶下一次真实发生的完整时刻。内部标签与推理 MUST 使用相对编码，出口 `nextAt` MUST 还原为与历史 `startTime` 相同的 unix 秒。系统 MUST NOT 再以间隔作为时刻头标签，MUST NOT 用上次发生时刻加间隔得到 `nextAt`。推理特征 MUST 包含当前时刻。用量头与用时头 MUST 仍直接学习该次用量或用时。1 小时超时 MUST NOT 进入模型。

#### Scenario: 出口是完整时刻秒

- **WHEN** 某已发生非预约桶推理成功并给出正 `nextAt`
- **THEN** 该 `nextAt` MUST 为 unix 秒
- **AND** MUST NOT 先输出间隔再由调用方加成时刻

#### Scenario: 推理看见当前时刻

- **WHEN** 同一宝宝历史未变，仅查询时刻从上午变到下午后再次推理
- **THEN** 时刻头 MUST 能使用当前时刻作为特征
- **AND** MUST NOT 在两次查询里被规定必须给出同一个尚未发生的旧点

### Requirement: Python 推理 SHALL 只返回当前之后的预测 JSON

`python-prediction` 的 infer 与 deliver 在成功时 MUST 返回桶级预测 JSON，MUST 只包含仍晚于当前时刻的正 `nextAt`。给不出未来时刻的桶 MUST 省略。系统 MUST NOT 因该次 infer 或 deliver 写入 Pro pending、alerts、activeEtas 或展示快照，MUST NOT 由 Python PUBLISH `app:predict:pro:notify`。

#### Scenario: 过点后的原料不再带回旧点

- **WHEN** 某桶上次猜点已早于当前时刻，且模型给出更晚的下一次时刻
- **THEN** Python 成功响应 MUST 含该更晚的正 `nextAt`
- **AND** MUST NOT 把已过点的旧猜当作本次原料 `nextAt`

#### Scenario: deliver 成功也不写 Pro 键

- **WHEN** Go 调用 deliver 且学习推理成功
- **THEN** 响应 MUST 含本次预测 JSON
- **AND** Python MUST NOT 改写 Pro Redis 数字键

### Requirement: Go SHALL 按 1 小时裁定 nextAt 并写回 Pro 键

Go MUST 作为 Pro pending、alerts、activeEtas 与展示快照的唯一写者。写回前 MUST 读取上一份展示，并按桶裁定 `nextAt`：旧猜仍未超过 1 小时则留旧；`now - 旧 nextAt > 3600` 且 Python 给出未来时刻则用新；超过 1 小时且 Python 未给出该桶则省略。无旧猜而 Python 给出未来时刻 MUST 直接用新。该桶自上次写回后已有新的真实发生时，MUST 立即作废旧猜。预约 MUST NOT 套该滚动。`activeEtas.expectEndAt` MUST NOT 套该 1 小时规则。裁定换用新 `nextAt` 时 MUST 把被替换的旧猜记入该桶漏记点，最多保留最近 3 个。关闭推演根 MUST 在写回前去掉。写回成功后 MUST PUBLISH `app:predict:pro:notify`。

#### Scenario: 未满 1 小时留旧猜

- **WHEN** 某桶旧 `nextAt` 已过点但尚未超过 1 小时，且该桶尚未记下新发生
- **THEN** 写回后的展示与 pending MUST 仍为该旧 `nextAt`
- **AND** MUST NOT 仅因 Python 已给出更晚时刻而提前换猜

#### Scenario: 超过 1 小时改用新猜

- **WHEN** 某桶旧 `nextAt` 已超过 1 小时仍未记下，且 Python 给出未来正 `nextAt`
- **THEN** 写回 MUST 使用 Python 的新 `nextAt`
- **AND** 展示 MUST 带上被替换的旧猜作为漏记点

#### Scenario: 真记下后立刻作废旧猜

- **WHEN** 该桶在旧猜之后新增了一条真实发生并完成写回
- **THEN** MUST NOT 再因 1 小时宽限保留旧 `nextAt`
- **AND** 该桶漏记点 MUST 清空

### Requirement: 刷新 Pro 快照 SHALL 先回旧展示再异步写回

`GET` Pro 快照时，Go MUST 先返回当前 Redis 展示。随后 MUST 异步向 Python 取当前预测，按 1 小时规则裁定并写回，再经 SSE 通知前端。没人打开 App 且无 CUD、关推演、ensure 或切轨时，系统 MUST NOT 仅因满 1 小时主动重算。

#### Scenario: 刷新先看到旧缓存

- **WHEN** 已选用 Pro 的客户端请求快照且 Redis 仍有上一份展示
- **THEN** 该次 GET MUST 先返回这份旧展示
- **AND** MUST NOT 等待本次 Python 推理完成才返回

#### Scenario: 无人刷新不因满小时重算

- **WHEN** 某桶旧 `nextAt` 已超过 1 小时，且没有快照刷新、CUD、关推演、ensure 或切轨
- **THEN** 系统 MUST NOT 仅因墙钟满 1 小时改写 Pro 键

## MODIFIED Requirements

### Requirement: python-prediction SHALL 按宝宝在线学习

`python-prediction` MUST 按 `deviceNo` 隔离支持增量更新的模型。首训样本 MUST 为该宝宝去掉预约后按发生时刻最近最多 1000 条非预约历史，MUST 混合各事件，MUST NOT 按预测桶切开训练。预约 MUST NOT 进入学习样本。样本 MUST 从该宝宝 ML Redis 窗读取。`infer`/`train`/`status`/`deliver` MUST NOT 直写 Go Redis。`deliver` 在学习与推理成功后 MUST 返回预测 JSON。非预约合计不足 30 条时 MUST NOT 首训。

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

### Requirement: Pro 出口 SHALL 覆盖推演开启且模型已给出正时刻的已发生桶

推理成功且模型已就绪时，对 ML 窗内已有真实发生、且所属预测页根卡推演仍开启的今日桶，若模型给出仍晚于当前时刻的正 `nextAt`，系统 MUST 在 Python 预测 JSON 中给出该桶。非合并根 MUST 按子桶分别给出。系统 MUST NOT 因该桶样本少于亲和门槛而省略已算出的正 `nextAt`。模型给不出未来时刻时 MUST 省略该桶，MUST NOT 用该桶间隔中位数、亲和算法或默认间隔补时刻。窗内从未发生的桶 MUST NOT 编造 `nextAt`。

#### Scenario: 开启且已发生的桶进入 Pro 结果

- **WHEN** 某非预约桶在 ML 窗内已有真实发生，所属根卡推演开启，且模型给出未来正 `nextAt`
- **THEN** 推理成功后的 JSON `events` MUST 含该桶正 `nextAt`
- **AND** MUST NOT 仅因该桶发生次数少于基础轨亲和门槛而省略

#### Scenario: 非合并子桶分别覆盖

- **WHEN** 营养品根非合并，AD 与 3D 均在窗内发生过且模型均给出未来正 `nextAt`，该根推演开启
- **THEN** JSON `events` MUST 同时含 AD 与 3D 的正 `nextAt`

#### Scenario: 模型给不出正间隔则省略不补

- **WHEN** 某已发生桶的时刻头不可用或给不出晚于当前时刻的 `nextAt`
- **THEN** 系统 MUST 省略该桶
- **AND** MUST NOT 用中位数、亲和或默认间隔写入该桶 `nextAt`

### Requirement: 关闭推演的根 SHALL 从 Pro 待办展示与预警拿掉

系统 MUST 按宝宝读取已存的关闭推演根 `eventId` 集合。Go 成功写 Pro 键时，MUST 从 pending、展示 `events` 与 `alerts` 中去掉这些根；非合并根 MUST 同时去掉其全部子桶。关闭的预约根 MUST NOT 再被合并进 Pro pending。学习与推理样本 MUST 仍包含这些根的非预约历史。关闭集合缺失或为空时 MUST 视为全部根推演开启。进行中 `activeEtas` MUST NOT 仅因关推演而删除。

#### Scenario: 关闭非合并根拿掉全部子桶

- **WHEN** 用户关闭营养品根推演且该根下 AD、3D 本可给出正 `nextAt`
- **THEN** 随后成功写入的 Pro pending 与展示 `events` MUST NOT 含 AD 或 3D
- **AND** `alerts` MUST NOT 再含这些子桶的告警

#### Scenario: 关闭根仍参与学习

- **WHEN** 某根推演已关闭，随后该宝宝新增一条该根下的非预约记录并完成写回
- **THEN** 系统 MUST 仍用该条做在线学习
- **AND** 写键结果 MUST 仍不含该关闭根

#### Scenario: 重新打开后加回已算出的桶

- **WHEN** 用户重新打开某根推演，且模型对该根下已发生桶给出未来正 `nextAt`
- **THEN** 随后成功写回 MUST 把该桶正 `nextAt` 写回 Pro pending

### Requirement: 新增记录 SHALL 逐条在线学习

已有模型后，每新增一条非预约记录，系统 MUST 对该宝宝模型做增量学习，MUST NOT 再等待新增满 30 条，MUST NOT 因新增路径执行 1000 条硬裁而拒绝学习。学习 MUST 使用 Go 通知中携带的该条记录。推理特征 MUST 可读取当时 ML 窗。学习完成后 MUST 立即用更新后的模型推理并返回本次 Pro 预测。预约新增 MUST NOT 触发时刻模型学习。

#### Scenario: 新增一条立即学习并预测

- **WHEN** 已有在线模型且成功新建一条非预约记录
- **THEN** 系统 MUST 用该条更新模型
- **AND** MUST 用更新后的模型返回本次 `nextAt` 结果
- **AND** MUST NOT 仍用更新前模型作为本次最终预测

#### Scenario: 新增超过 100 条仍继续学习

- **WHEN** 首训后累计新增使见过的非预约记录超过 1000 条
- **THEN** 系统 MUST 继续对新增记录做增量学习
- **AND** MUST NOT 仅因超过 1000 条而停止新增学习

### Requirement: 学习 SHALL 使用混合历史且出口仍按今日桶

学习 MUST 让模型接触混合事件及其用量、用时，MUST NOT 以亲和钟点权重、月龄半衰期、直方图护栏或漏记追赶作为 Pro 预测规则。推理出口 MUST 仍按今日预测桶：`mergePredict=true` 且有子的根只输出根级正 `nextAt`，MUST NOT 挂 `expectKind`、用量或用时；非合并事件在有把握时 MUST 可带 expect。模型 MUST 能在学习中使用合并根下叶子的用量或用时。某桶无法给出未来正 `nextAt` 时 MUST 省略该桶，MUST NOT 伪造时刻。`nextAt` MUST 由时刻头直接给出的完整时刻还原为 unix 秒。系统 MUST NOT 再按间隔计算 `nextAt`。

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

- **WHEN** 模型直接给出的 `nextAt` 距当前时刻不足 60 秒但仍晚于当前时刻
- **THEN** 系统 MUST 按该时刻输出，或在无法给出可用未来时刻时省略该桶
- **AND** MUST NOT 把该时刻改写成当前之后整 60 秒

### Requirement: nextAt SHALL 与该桶已观察间隔同一量级

首训或重建后，若该桶历史相邻发生间隔明显长于 1 分钟，推理给出的 `nextAt` MUST 与该桶已观察节律同一量级。系统 MUST NOT 在多个桶上一律给出当前时刻之后整 60 秒。

#### Scenario: 常规喂养间隔不再是加一分钟

- **WHEN** 该宝宝睡眠或喂养间隔多为数小时，且在线模型已完成首训或重建并推理成功
- **THEN** 对应桶的 `nextAt` MUST 明显晚于当前时刻之后 60 秒
- **AND** MUST NOT 对多个桶一律给出当前时刻之后整一分钟

### Requirement: 旧版 MLP 在线模型 MUST 作废并按近窗重建

盘上 version 4 及更早的模型文件 MUST NOT 再当作可推理的当前在线模型。该宝宝非预约合计不少于 30 条时，下一次 train、infer 或 deliver MUST 按当时最近最多 1000 条非预约重建当前版本模型后再给出预测。重建完成前 MUST NOT 继续用旧权重输出 `nextAt` 或 expect。

#### Scenario: 部署后旧模型触发重建

- **WHEN** 盘上仍是 version 4 间隔头模型，且该宝宝非预约不少于 30 条，随后发生 train、infer 或 deliver
- **THEN** 系统 MUST 重建当前版本在线模型
- **AND** 成功响应中的 `nextAt` MUST 来自重建后的模型

#### Scenario: 旧模型只读状态未完成

- **WHEN** 盘上仍是 version 4 间隔头模型且只读查询 status
- **THEN** `trained` MUST 为假
- **AND** MUST NOT 把该文件报成当前可用在线模型

### Requirement: 推理结果含结构化节律告警

写回后的 Pro 告警 MUST 能为每个有风险的非预约事件附带结构化告警列表。每条 MUST 含 `level`、`eventId`、`code`、`message`。列表 MUST 可按重要性排序，供客户端展示最重要一条与全文。告警 `code` MUST 仅为节律偏离类，至少可出现 `long_gap` 与 `short_gap`。系统 MUST NOT 产出 `code=overdue`，MUST NOT 因当前时间已晚于 `nextAt` 而写入「已超过预计时刻」类预警。告警 MUST 按 Go 裁定后的展示 `nextAt` 计算。关闭推演根上的告警 MUST 在写键前去掉。

#### Scenario: 多条告警可排序

- **WHEN** 写回判定同一宝宝有不少于两条节律告警
- **THEN** 响应 MUST 给出可比较 `level` 的结构化列表
- **AND** MUST NOT 只返回无法拆分的整段自然语言而不带 `eventId`/`code`

#### Scenario: 过期不再出 overdue 预警

- **WHEN** 某开启推演桶的裁定后 `nextAt` 已早于当前时间
- **THEN** Pro `alerts` MUST NOT 含该桶 `code=overdue`
- **AND** 若同时存在间隔明显偏离，MAY 仍给出 `long_gap` 或 `short_gap`

### Requirement: python-prediction SHALL 提供只读模型运维状态

`python-prediction` MUST 提供按 `deviceNo` 查询的内部只读状态接口，并 MUST 校验与 train/infer 相同的内部密钥。查询 MUST NOT 训练、MUST NOT 推理、MUST NOT 写入或替换模型文件，MUST NOT 创建该宝宝模型目录。`trained` 为真 MUST 表示盘上存在可加载的当前版本在线模型。version 4 及更早的文件 MUST NOT 使 `trained` 为真。

#### Scenario: 无密钥拒绝

- **WHEN** 状态查询缺少有效内部密钥
- **THEN** prediction MUST 拒绝该请求

#### Scenario: 查询不写盘

- **WHEN** 运维侧按 `deviceNo` 查询尚无模型目录的宝宝
- **THEN** 响应 MUST 表明未完成
- **AND** MUST NOT 因此创建模型文件或目录

#### Scenario: 旧 MLP 文件不算已完成

- **WHEN** 盘上只有 version 4 间隔头模型文件且只读查询成功
- **THEN** `trained` MUST 为假
- **AND** MUST NOT 因此改写或删除该文件

## REMOVED Requirements

### Requirement: deliver MUST 权威写入 Pro 数字并通知

**Reason**: Pro 数字键改由 Go 裁定后写回并 PUBLISH，Python 不再作为展示权威。
**Migration**: Go 调用 Python 取得学习/推理 JSON 后自行写 Pro 键、投递叫醒、Refresh 与 PUBLISH。
