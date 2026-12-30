# Spec Delta

## ADDED Requirements

### Requirement: Pro 出口 SHALL 按根给出胜出子

推理成功且模型已就绪时，Python 预测 JSON、写回后的展示与 pending MUST 按非预约根给出：每个根至多一条。无子的根 MUST 用该根自己的未来正 `nextAt`。有子的根 MUST 在已发生且能给出未来时刻的子里，取 `nextAt` 最早的胜出子；根条目的 `nextAt` MUST 等于该子自己给出的预测时刻，MUST 带 `leafEventId` 标出该子。胜出子有用量或用时把握时，根条目 MUST 带该子 expect。Pro MUST NOT 再按 `mergePredict` 决定出口形状。窗内该根及其子均从未发生，或没有子能给出未来时刻时，MUST 省略该根。

#### Scenario: 有子根给出胜出子时刻

- **WHEN** 喂养根下配方奶与母乳均已发生，且配方奶的未来 `nextAt` 早于母乳
- **THEN** JSON `events` MUST 只含该喂养根一条
- **AND** 该条 `nextAt` MUST 等于配方奶自己给出的预测时刻
- **AND** 该条 MUST 含 `leafEventId` 指向配方奶

#### Scenario: 原先合并根也可带 expect

- **WHEN** 喂养根目录标记为合并预测，胜出子为配方奶且用量有把握
- **THEN** 该根条目 MUST 含正 `nextAt`
- **AND** MUST 可含 `expectKind=amount` 与正 `expectAmount`
- **AND** MUST NOT 因 `mergePredict=true` 而剥掉 expect

#### Scenario: 无子根预测自己

- **WHEN** 睡眠根无子，窗内已有睡眠发生，且模型给出未来正 `nextAt`
- **THEN** JSON `events` MUST 含该睡眠根正 `nextAt`
- **AND** MUST NOT 要求另造一个子标识

#### Scenario: 胜出子并列时取更早

- **WHEN** 某根下两个已发生子给出同一最早未来 `nextAt`
- **THEN** 该根条目 MUST 只标出一个胜出子
- **AND** MUST 取 `leafEventId` 较小的那一个

### Requirement: version 8 在线模型 MUST 作废并按近窗重建

估计器、特征与 Pro 出口变化后，盘上 version 8 及更早的模型文件 MUST NOT 再当作可推理的当前在线模型。该宝宝非预约合计不少于 30 条时，下一次 train、infer 或 deliver MUST 按当时最近最多 1000 条非预约重建当前版本模型后再给出预测。重建完成前 MUST NOT 继续用旧权重输出 `nextAt` 或 expect。只读 status MUST NOT 把 version 8 文件报成已完成。

#### Scenario: 部署后 version 8 触发重建

- **WHEN** 盘上仍是 version 8 在线模型，且该宝宝非预约不少于 30 条，随后发生 train、infer 或 deliver
- **THEN** 系统 MUST 重建当前版本在线模型
- **AND** 成功响应中的 `nextAt` MUST 来自重建后的模型

#### Scenario: version 8 只读状态未完成

- **WHEN** 盘上仍是 version 8 在线模型且只读查询 status
- **THEN** `trained` MUST 为假
- **AND** 当下原因 MUST 能识别为旧模型
- **AND** MUST NOT 因此改写或删除该文件

## MODIFIED Requirements

### Requirement: python-prediction SHALL 按宝宝在线学习

`python-prediction` MUST 按 `deviceNo` 隔离按宝宝模型。首训样本 MUST 为该宝宝去掉预约后按发生时刻最近最多 1000 条非预约历史，MUST 混合各事件，MUST NOT 按预测桶切开训练。预约 MUST NOT 进入学习样本。样本 MUST 从该宝宝 ML Redis 窗读取。`infer`/`train`/`status`/`deliver` MUST NOT 直写 Go Redis。`deliver` 在学习与推理成功后 MUST 返回预测 JSON。非预约合计不足 30 条时 MUST NOT 首训。首训与重建 MUST 使用全部混合非预约样本，MUST NOT 只保留夜间记录，MUST NOT 按 20:00 至次日 6:00 过滤或打标后再学习。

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

#### Scenario: 白天记录仍进入学习

- **WHEN** 最近非预约同时含白天小睡、白天喂养与夜间长睡
- **THEN** 首训与重建 MUST 仍使用这些白天记录
- **AND** MUST NOT 只把 20:00 至次日 6:00 开始的记录留给模型

#### Scenario: 19 点开始的长睡仍进入学习

- **WHEN** 一条用时记录上海时区 19:13 开始、次日清晨结束
- **THEN** 首训与重建 MUST 仍使用该条
- **AND** MUST NOT 仅因开始钟点早于 20:00 而丢掉该条

### Requirement: 时刻头 SHALL 直接学习下一次完整时刻

按宝宝学习 MUST 让时刻头直接学习该叶子下一次真实发生的完整时刻。内部标签与推理 MUST 使用相对编码，出口 `nextAt` MUST 还原为与历史 `startTime` 相同的 unix 秒，且 MUST 与该叶子 `lastStart`、预约 `nextAt` 同一量级。系统 MUST NOT 再以间隔作为时刻头标签，MUST NOT 用上次发生时刻加间隔得到 `nextAt`。推理特征 MUST 包含当前时刻，MUST 包含各用量、用时事件最近一次已完成量，MUST 能看见昨夜开始的长睡即使随后已连续记下多条白天记录。用量头与用时头 MUST 仍直接学习该次用量或用时，并 MUST 使用与时刻头相同的最近已完成用量、用时。系统 MUST NOT 再构造夜间维槽。1 小时超时 MUST NOT 进入模型。

#### Scenario: 出口是完整时刻秒

- **WHEN** 某已发生非预约叶子推理成功并给出正 `nextAt`
- **THEN** 该 `nextAt` MUST 为 unix 秒
- **AND** MUST NOT 先输出间隔再由调用方加成时刻
- **AND** MUST 与该条 `lastStart` 同为 unix 秒量级

#### Scenario: 推理看见当前时刻

- **WHEN** 同一宝宝历史未变，仅查询时刻从上午变到下午后再次推理
- **THEN** 时刻头 MUST 能使用当前时刻作为特征
- **AND** MUST NOT 在两次查询里被规定必须给出同一个尚未发生的旧点

#### Scenario: 推理看见夜间维特征

- **WHEN** 该宝宝昨夜有一次开始于 19:13 的长睡，随后白天又记下多条非预约并再次推理
- **THEN** 时刻头与用时头 MUST 能使用该次长睡的开始钟点与用时
- **AND** MUST NOT 仅因白天记录已超过 8 条就把该长睡从特征中丢掉
- **AND** MUST NOT 仅因开始钟点早于 20:00 而不让模型看见该条

#### Scenario: 推理看见跨事件最近用量用时

- **WHEN** 该宝宝最近已有配方奶用量与睡眠用时，且随后又记下多条其它非预约后再次推理
- **THEN** 时刻头、用时头与用量头 MUST 仍能使用这些最近已完成量
- **AND** MUST NOT 只让被预测的那一个叶子看见自己的量

### Requirement: Python 推理 SHALL 只返回当前之后的预测 JSON

`python-prediction` 的 infer 与 deliver 在成功时 MUST 返回根级预测 JSON，MUST 只包含仍晚于当前时刻、且为 unix 秒量级的正 `nextAt`。给不出未来时刻，或给不出 unix 秒量级时刻的根 MUST 省略。系统 MUST NOT 因该次 infer 或 deliver 写入 Pro pending、alerts、activeEtas 或展示快照，MUST NOT 由 Python PUBLISH `app:predict:pro:notify`。

#### Scenario: 过点后的原料不再带回旧点

- **WHEN** 某根上次猜点已早于当前时刻，且模型给出更晚的下一次时刻
- **THEN** Python 成功响应 MUST 含该更晚的正 `nextAt`
- **AND** MUST NOT 把已过点的旧猜当作本次原料 `nextAt`

#### Scenario: deliver 成功也不写 Pro 键

- **WHEN** Go 调用 deliver 且学习推理成功
- **THEN** 响应 MUST 含本次预测 JSON
- **AND** Python MUST NOT 改写 Pro Redis 数字键

#### Scenario: 无密钥拒绝且不写 Redis

- **WHEN** 请求 deliver 缺少有效内部密钥
- **THEN** 系统 MUST 拒绝
- **AND** MUST NOT 改写 Pro Redis 键

#### Scenario: infer 仍不写键

- **WHEN** Go 仅调用 infer 做语音问答
- **THEN** 系统 MUST 返回推理 JSON
- **AND** MUST NOT 因该次 infer 改写 Pro Redis

#### Scenario: 关推演后的只读推理不重建

- **WHEN** Go 因用户关闭某根推演通知 deliver 且 `mutation=none`
- **THEN** 系统 MUST 用当前模型推理并返回 JSON
- **AND** MUST NOT 仅因这次开关变更重建在线模型

#### Scenario: 非 unix 秒量级的 nextAt 省略

- **WHEN** 某叶子时刻头给出的正值不是与当前时刻同一量级的 unix 秒
- **THEN** 成功响应 MUST 省略依赖该叶子的根条目
- **AND** MUST NOT 用中位数、亲和或默认间隔补一个 `nextAt`

### Requirement: 出口时间点 SHALL 与 lastStart 同为 unix 秒

推理成功给出的 `nextAt`、`lastStart`、`startAt` 与正 `expectEndAt` MUST 为与该叶子或根 `lastStart` 及预约 `nextAt` 相同格式的 unix 秒，MUST 与当前时刻同一量级。有子根的 `lastStart` MUST 为胜出子自己的最近发生时刻。`medianSec` 与正 `expectDurationSec` MUST 为秒级时长。系统 MUST NOT 返回毫秒、微秒或模型爆炸后的非秒级时间点或时长。

#### Scenario: 机器学习 nextAt 与 lastStart 同格式

- **WHEN** 某已发生非预约根推理成功并给出正 `nextAt` 与 `lastStart`
- **THEN** 该 `nextAt` 与 `lastStart` MUST 同为 unix 秒
- **AND** `nextAt` MUST NOT 比 `lastStart` 多数个数量级

#### Scenario: 进行中结束时刻也是 unix 秒

- **WHEN** 进行中用时计时给出正 `expectEndAt`
- **THEN** `startAt` 与 `expectEndAt` MUST 同为 unix 秒
- **AND** MUST NOT 把秒级 `startAt` 加上非秒级用时得到结束时刻

### Requirement: 混合尺度特征下时刻头 SHALL 仍给出历史量级时刻

首训或重建后，时刻头 MUST 在现有混合特征上给出可还原为 unix 秒的未来 `nextAt`。特征中同时存在接近 0 到 1 的钟点维、按小时计的间隔与已过时长，以及偶发跨很多天的间隔时，系统 MUST NOT 把时刻头训成非 unix 秒量级，MUST NOT 因此对全部已发生非预约根一律省略。给不出合法未来时刻的根 MUST 省略，MUST NOT 用中位数、亲和、默认间隔或截断爆炸值补时刻。

#### Scenario: 含跨天长间隔的窗重建后仍给出 unix 秒时刻

- **WHEN** 该宝宝 ML 窗内时刻已是 unix 秒，且至少一叶相邻发生间隔达到数十天，随后完成当前版本首训或重建并推理成功
- **THEN** 成功响应 MUST 含至少一个已发生非预约根的正 `nextAt`
- **AND** 这些 `nextAt` MUST 为与该根 `lastStart` 同一量级的 unix 秒
- **AND** MUST NOT 对全部已发生非预约根一律省略

#### Scenario: 爆炸偏移不得补点

- **WHEN** 某叶子时刻头给出的值无法还原为晚于当前时刻的 unix 秒
- **THEN** 系统 MUST 省略依赖该叶子的根条目
- **AND** MUST NOT 用中位数、亲和、默认间隔或截断后的数字写入该根 `nextAt`

### Requirement: Pro 出口 SHALL 覆盖推演开启且模型已给出正时刻的已发生桶

推理成功且模型已就绪时，对 ML 窗内已有真实发生的非预约根，若该根自身或某个已发生子能给出仍晚于当前时刻的正 `nextAt`，系统 MUST 在 Python 预测 JSON 中给出该根，MUST NOT 因所属根卡推演关闭而省略。有子的根 MUST 只给出一条，对应最近要发生的胜出子。系统 MUST NOT 因样本少于亲和门槛而省略已算出的正 `nextAt`。模型给不出未来时刻时 MUST 省略该根，MUST NOT 用间隔中位数、亲和算法或默认间隔补时刻。窗内该根及其子均从未发生时 MUST NOT 编造 `nextAt`。

#### Scenario: 开启且已发生的桶进入 Pro 结果

- **WHEN** 某非预约根或其子在 ML 窗内已有真实发生，所属根卡推演开启，且模型给出未来正 `nextAt`
- **THEN** 推理成功后的 JSON `events` MUST 含该根正 `nextAt`
- **AND** MUST NOT 仅因发生次数少于基础轨亲和门槛而省略

#### Scenario: 非合并子桶分别覆盖

- **WHEN** 营养品根下 AD 与 3D 均在窗内发生过且模型均给出未来正 `nextAt`，AD 的 `nextAt` 更早，该根推演开启
- **THEN** JSON `events` MUST 只含该营养品根一条
- **AND** 该条 `nextAt` MUST 等于 AD 自己给出的预测时刻
- **AND** MUST NOT 同时列出 AD 与 3D 两条根级结果

#### Scenario: 模型给不出正间隔则省略不补

- **WHEN** 某已发生根及其子的时刻头均不可用或给不出晚于当前时刻的 `nextAt`
- **THEN** 系统 MUST 省略该根
- **AND** MUST NOT 用中位数、亲和或默认间隔写入该根 `nextAt`

#### Scenario: 关闭根仍进入 Python JSON

- **WHEN** 某非预约根或其子在 ML 窗内已有真实发生，所属根卡推演已关闭，且模型给出未来正 `nextAt`
- **THEN** 推理成功后的 JSON `events` MUST 仍含该根正 `nextAt`
- **AND** MUST NOT 仅因关闭集合读取失败而省略该根或让本次推理失败

### Requirement: 关闭推演的根 SHALL 从 Pro 待办展示与预警拿掉

系统 MUST 按宝宝读取已存的关闭推演根 `eventId` 集合。Go 成功写 Pro 推送待办时，MUST 从 pending 中去掉这些根。关闭的预约根 MUST NOT 再被合并进 Pro pending。展示快照 `events` 与 `alerts` MUST 保留这些根已算出的结果。学习与推理样本 MUST 仍包含这些根的非预约历史。关闭集合缺失、为空、无法解析或读取失败时 MUST 视为全部根推演开启。进行中 `activeEtas` MUST NOT 仅因关推演而删除。

#### Scenario: 关闭非合并根拿掉全部子桶

- **WHEN** 用户关闭营养品根推演且该根本可给出正 `nextAt`
- **THEN** 随后成功写入的 Pro pending MUST NOT 含该营养品根
- **AND** 展示 `events` MUST 仍可含该根的正 `nextAt`

#### Scenario: 关闭根仍参与学习

- **WHEN** 某根推演已关闭，随后该宝宝新增一条该根下的非预约记录并完成写回
- **THEN** 系统 MUST 仍用该条做重建学习
- **AND** 写回后的展示 MUST 仍可含该关闭根的裁定结果
- **AND** Pro pending MUST 仍不含该关闭根

#### Scenario: 重新打开后加回已算出的桶

- **WHEN** 用户重新打开某根推演，且展示快照已含该根的未来正 `nextAt`
- **THEN** 随后成功写回 MUST 把该根正 `nextAt` 写回 Pro pending
- **AND** 展示 MUST NOT 要求先删再算才能再次给出该根

#### Scenario: 关闭集合读失败按全部开启

- **WHEN** Go 写回时关闭集合 Redis 读取失败，且 Python 已返回可用预测 JSON
- **THEN** 系统 MUST 视为全部根推演开启并继续写回
- **AND** MUST NOT 仅因该次读取失败把展示标为失败

### Requirement: 新增记录 SHALL 逐条在线学习

已有模型后，每新增一条非预约记录，系统 MUST 先按当时 ML 窗最近最多 1000 条混合非预约重建该宝宝模型，MUST NOT 再对该条做逐条增量更新，MUST NOT 再等待新增满 30 条。重建 MUST 使用当时窗内已含该条的混合非预约历史。重建完成后 MUST 立即用重建后的模型推理并返回本次 Pro 预测。预约新增 MUST NOT 触发时刻模型学习。

#### Scenario: 新增一条立即学习并预测

- **WHEN** 已有在线模型且成功新建一条非预约记录
- **THEN** 系统 MUST 按当时窗内近 1000 条非预约重建模型
- **AND** MUST 用重建后的模型返回本次 `nextAt` 结果
- **AND** MUST NOT 仍用更新前模型作为本次最终预测

#### Scenario: 新增超过 100 条仍继续学习

- **WHEN** 首训后累计新增使见过的非预约记录超过 1000 条
- **THEN** 随后新增 MUST 仍按当时窗内最近最多 1000 条非预约重建
- **AND** MUST NOT 仅因超过 1000 条而停止该次学习

### Requirement: 新增学习后 MUST NOT 再启动后台满额重训

已有在线模型后，每新增、修改或删除非预约记录，系统 MUST 在当次请求内按近 1000 条非预约重建，并用重建后的模型完成本次推理。系统 MUST NOT 把该重建改成异步后台任务，MUST NOT 因距上次训练累计新增达到 30 条或其他固定新增次数，再另启一次后台整模重训。首训门槛「非预约合计不少于 30 条」MUST 仍只用于首次产出模型。

#### Scenario: 新增一条不启动后台重训

- **WHEN** 已有在线模型且成功新建一条非预约并完成本次重建与推理
- **THEN** 本次返回的预测 MUST 来自重建后的在线模型
- **AND** MUST NOT 再启动后台重训

#### Scenario: 累计新增满 30 条仍只增量学习

- **WHEN** 已有在线模型，且距上次首训或重建后又新增满 30 条非预约
- **THEN** 随后这次新增 MUST 仍在当次请求内重建并立即推理
- **AND** MUST NOT 另启后台整模重训

#### Scenario: 改删仍当次重建

- **WHEN** 用户修改或删除已学习的非预约记录
- **THEN** 系统 MUST 仍在当次请求内按近 1000 条非预约重建并推理
- **AND** MUST NOT 把该重建改成异步后台任务

### Requirement: 改删 SHALL 取近 100 条重建

用户手动修改或删除历史，以及补记导致既有窗口语义变化时，系统 MUST 从 ML Redis 窗读取去掉预约后按发生时刻最近最多 1000 条非预约，重建该宝宝模型，再用重建后的模型推理。重建完成前 MUST NOT 把改删前模型当作本次最终 Pro 预测。系统 MUST NOT 为该次重建翻页拉取 history `v2/list`。新增非预约 MUST 走与改删相同的当次近窗重建。

#### Scenario: 修改用量后重建

- **WHEN** 用户把一条已学习的配方奶用量从 120 改为 80
- **THEN** 系统 MUST 按窗内近 1000 条非预约重建模型
- **AND** MUST 用重建后的模型返回预测

#### Scenario: 删除记录后重建

- **WHEN** 用户删除一条已进入模型的非预约记录
- **THEN** 系统 MUST 按窗内近 1000 条非预约重建模型
- **AND** MUST NOT 继续把已删记录当作有效学习事实

#### Scenario: 新增后也按近窗重建

- **WHEN** 用户新增一条非预约配方奶
- **THEN** 系统 MUST 按窗内近 1000 条非预约重建模型
- **AND** MUST NOT 只对这一条做增量更新后返回预测

### Requirement: 学习 SHALL 使用混合历史且出口仍按今日桶

学习 MUST 让模型接触混合事件及其用量、用时，MUST NOT 以亲和钟点权重、月龄半衰期、直方图护栏、漏记追赶、夜间窗打标或 `mergePredict` 作为 Pro 预测规则。推理出口 MUST 按根给出：无子的根用该根自己的正 `nextAt`；有子的根只用胜出子自己的正 `nextAt`，并标出该子。有把握时根条目 MUST 可带该胜出叶子的 expect。模型 MUST 能在学习中使用根下叶子的用量或用时。某根无法给出未来正 `nextAt` 时 MUST 省略该根，MUST NOT 伪造时刻。`nextAt` MUST 由时刻头直接给出的完整时刻还原为 unix 秒。系统 MUST NOT 再按间隔计算 `nextAt`。系统 MUST NOT 拆成小睡与夜睡两个出口。各用量、用时事件最近已完成量 MUST 作为额外特征，MUST NOT 替代混合历史。

#### Scenario: 合并根只出根时刻

- **WHEN** 喂养根下配方奶的未来 `nextAt` 早于母乳且推理成功
- **THEN** 该根条目 MUST 含正 `nextAt`
- **AND** 该 `nextAt` MUST 等于配方奶自己给出的预测时刻
- **AND** MUST 标出配方奶为下一个子

#### Scenario: 合并学习仍可见叶子量

- **WHEN** 喂养根下存在配方奶用量与母乳时长记录并完成学习
- **THEN** 学习过程 MUST 能使用这些叶子量
- **AND** 出口 MUST 按该根一条给出

#### Scenario: 非合并可带 expect

- **WHEN** 配方奶作为某根胜出子推理成功且用量有把握
- **THEN** 该根条目 MUST 含正 `nextAt`、`expectKind=amount` 与正 `expectAmount`

#### Scenario: 不足六十秒的正间隔不得改写成一分钟

- **WHEN** 模型直接给出的 `nextAt` 距当前时刻不足 60 秒但仍晚于当前时刻
- **THEN** 系统 MUST 按该时刻输出，或在无法给出可用未来时刻时省略该根
- **AND** MUST NOT 把该时刻改写成当前之后整 60 秒

#### Scenario: 睡眠出口仍是同一桶

- **WHEN** 同一睡眠根在白天小睡后与傍晚分别推理成功
- **THEN** 两次 MUST 仍按该睡眠根给出正 `nextAt`
- **AND** MUST NOT 改成分别输出小睡根与夜睡根

#### Scenario: 合并根推理仍看见叶子最近量

- **WHEN** 喂养根下叶子已有最近配方奶用量或母乳用时，且推理成功
- **THEN** 这些叶子的时刻推理特征 MUST 仍含这些最近已完成量
- **AND** 出口 MUST 只给该根一条结果

### Requirement: 推理特征 SHALL 钉住各用量用时事件最近已完成量

按宝宝学习与推理的当次特征 MUST 钉住各用量、用时事件最近一次已完成的量。用量事件 MUST 钉最近一次正用量，用时事件 MUST 钉最近一次正用时。进行中且尚无结束的用时 MUST NOT 当作已完成用时。缺项 MUST 填 0。这些钉扎量 MUST 对所有预测叶子可见。系统 MUST NOT 按事件是否为睡眠另开一套钉扎规则，MUST NOT 按 20:00 至次日 6:00 决定钉不钉。权重 MUST 由估计器学习。系统 MUST NOT 人工规定下次时刻必须后移，MUST NOT 在推理时放大这些钉扎量。

#### Scenario: 回看被挤出后仍看见白天用量用时

- **WHEN** 该宝宝刚记下配方奶用量与白天睡眠用时，随后又连续记下不少于 8 条其它非预约，并再次推理
- **THEN** 当次特征 MUST 仍含该次配方奶用量与该次白天睡眠用时
- **AND** MUST NOT 仅因这些记录已离开最近 8 条就把它们从当次特征丢掉

#### Scenario: 睡眠特征能看见配方奶用量

- **WHEN** 该宝宝最近有一次已完成的配方奶用量，随后推理睡眠
- **THEN** 该次睡眠推理特征 MUST 含这次配方奶用量
- **AND** MUST NOT 只把用量留给配方奶自己的推理

#### Scenario: 配方奶特征能看见睡眠用时

- **WHEN** 该宝宝最近有一次已结束的睡眠用时，随后推理配方奶
- **THEN** 该次配方奶推理特征 MUST 含这次睡眠用时
- **AND** MUST NOT 按是否睡眠决定要不要钉住该用时

#### Scenario: 进行中用时不冒充已完成

- **WHEN** 一条用时记录已开始但尚无结束时刻，并再次推理
- **THEN** 该条 MUST NOT 作为已完成用时写入对应钉扎槽
- **AND** 该记录结束并写回后，当次特征 MUST 能改用这次正用时

#### Scenario: 不规定长觉或吃多必须后移

- **WHEN** 最近一次睡眠用时长于以往，或最近一次配方奶用量大于以往，且模型已就绪并推理成功
- **THEN** 系统 MUST 仍只按时刻头给出的未来 `nextAt` 出口
- **AND** MUST NOT 仅因这次用时或用量更大就把 `nextAt` 人工改晚

### Requirement: 在线学习 SHALL 使用可逐条更新的稳定估计器

按宝宝学习 MUST 使用能根据混合历史自学昼夜与时量的树模型。首训与 CUD 重建 MUST 仍走该估计器。系统 MUST NOT 再要求逐条 `partial_fit`，MUST NOT 继续用无法自学昼夜的线性头给出 Pro 预测。该估计器 MUST 在现有混合特征上保持稳定：出现按小时计的间隔、已过时长或偶发跨很多天的间隔时，首训或重建后仍 MUST 学到与该宝宝历史同一量级的时刻、用时与用量。

#### Scenario: 首训后即可按新估计器推理

- **WHEN** 宝宝非预约不少于 30 条且完成首训
- **THEN** 随后推理 MUST 使用该树模型估计器
- **AND** MUST 仍按根返回正 `nextAt`

#### Scenario: 偶发长间隔后仍按稳定估计器出数

- **WHEN** 该宝宝混合窗含偶发跨很多天的间隔，且已完成当前版本首训或重建
- **THEN** 随后推理 MUST 仍使用该树模型估计器
- **AND** MUST 对仍能给出未来时刻的已发生根返回正 `nextAt`

### Requirement: nextAt SHALL 与该桶已观察间隔同一量级

首训或重建后，若该叶子历史相邻发生间隔明显长于 1 分钟，推理给出的 `nextAt` MUST 与该叶子已观察节律同一量级。根条目的 `nextAt` MUST 沿用其胜出叶子的该时刻。系统 MUST NOT 在多个根上一律给出当前时刻之后整 60 秒。系统 MUST NOT 因时刻头爆炸而对多个已发生根一律省略，也 MUST NOT 给出比 `lastStart` 多数个数量级的 `nextAt`。

#### Scenario: 常规喂养间隔不再是加一分钟

- **WHEN** 该宝宝睡眠或喂养间隔多为数小时，且在线模型已完成首训或重建并推理成功
- **THEN** 对应根的 `nextAt` MUST 明显晚于当前时刻之后 60 秒
- **AND** MUST NOT 对多个根一律给出当前时刻之后整一分钟

#### Scenario: 重建后喂养睡眠桶重新出现

- **WHEN** 该宝宝喂养或睡眠间隔多为数小时，当前版本模型已按秒级 ML 窗重建并推理成功
- **THEN** 对应已发生根 MUST 给出与该节律同一量级的 unix 秒 `nextAt`
- **AND** MUST NOT 只留下预约项而没有任何机器学习根

### Requirement: 非合并 expect SHALL 与已观察用时用量同一量级

用时、用量在有把握时 MUST 与该宝宝已观察用时、用量同一量级。根条目若带 expect，MUST 使用其胜出叶子的 expect。已观察睡眠用时多为数十分钟到数小时时，MUST NOT 给出个位数秒。已观察配方奶用量多为数十到数百时，MUST NOT 给出个位数用量。

#### Scenario: 睡眠用时不再是个位数秒

- **WHEN** 睡眠已有多条已结束记录，用时多为数十分钟到数小时，且推理成功并带 duration expect
- **THEN** `expectDurationSec` MUST 与这些已观察用时同一量级
- **AND** MUST NOT 给出个位数秒

#### Scenario: 配方奶用量不再是个位数

- **WHEN** 配方奶已有多条用量记录，用量多为数十到数百，且作为胜出子推理成功并带 amount expect
- **THEN** `expectAmount` MUST 与这些已观察用量同一量级
- **AND** MUST NOT 给出个位数用量

### Requirement: 推理响应 SHALL 含 expect 与进行中 ETA

推理成功时，胜出叶子有把握的根条目 MUST 带与基础待办对齐的 expect 字段。对进行中用时，响应 MUST 含 `activeEtas` 项（`rootEventId`、`leafEventId`、`startAt`，有把握时正 `expectEndAt`）。单根输出 MUST 只取决于该宝宝在线模型与当前有效历史，MUST NOT 因单叶样本少而改走亲和回落。用时、用量 expect MUST 与该宝宝已观察用时、用量同一量级，MUST NOT 用个位数秒或个位数用量充数。进行中 `expectEndAt` MUST 按该用时 expect 计算。Pro MUST NOT 再因 `mergePredict` 而省略进行中的正 `expectEndAt`。

#### Scenario: 非合并推理带 expect

- **WHEN** 睡眠根推理成功且用时有把握
- **THEN** 该条 MUST 含 `eventId`、正 `nextAt`、`expectKind=duration` 与正 `expectDurationSec`
- **AND** 当已观察睡眠用时多为数十分钟到数小时时，`expectDurationSec` MUST NOT 为个位数秒

#### Scenario: 非合并进行中给出预计结束

- **WHEN** 睡眠正在计时且该叶用时预测可用
- **THEN** `activeEtas` MUST 含该进行中项及正 `expectEndAt`
- **AND** 当已观察睡眠用时多为数十分钟到数小时时，`expectEndAt` MUST NOT 只比 `startAt` 晚个位数秒

#### Scenario: 原先合并根进行中也可给预计结束

- **WHEN** 喂养根目录标记为合并预测，母乳正在计时且该叶用时预测可用
- **THEN** `activeEtas` MUST 含该进行中项及正 `expectEndAt`

### Requirement: Go SHALL 按 1 小时裁定 nextAt 并写回 Pro 键

Go MUST 作为 Pro pending、alerts、activeEtas 与展示快照的唯一写者。写回前 MUST 读取上一份展示，并按根裁定 `nextAt`：旧猜仍未超过 1 小时则留旧；`now - 旧 nextAt > 3600` 且 Python 给出未来时刻则用新；超过 1 小时且 Python 未给出该根则省略。无旧猜而 Python 给出未来时刻 MUST 直接用新。该根自上次写回后已有新的真实发生时，MUST 立即作废旧猜。预约 MUST NOT 套该滚动。`activeEtas.expectEndAt` MUST NOT 套该 1 小时规则。裁定换用新 `nextAt` 时 MUST 把被替换的旧猜记入该根漏记点，最多保留最近 3 个。关闭推演根 MUST NOT 仅因开关从展示快照去掉。写回成功后 MUST PUBLISH `app:predict:pro:notify`。有子根写回时 MUST 保留 Python 给出的 `leafEventId` 与该子 expect。

#### Scenario: 未满 1 小时留旧猜

- **WHEN** 某根旧 `nextAt` 已过点但尚未超过 1 小时，且该根尚未记下新发生
- **THEN** 写回后的展示与 pending MUST 仍为该旧 `nextAt`
- **AND** MUST NOT 仅因 Python 已给出更晚时刻而提前换猜

#### Scenario: 超过 1 小时改用新猜

- **WHEN** 某根旧 `nextAt` 已超过 1 小时仍未记下，且 Python 给出未来正 `nextAt`
- **THEN** 写回 MUST 使用 Python 的新 `nextAt`
- **AND** 展示 MUST 带上被替换的旧猜作为漏记点

#### Scenario: 真记下后立刻作废旧猜

- **WHEN** 该根在旧猜之后新增了一条真实发生并完成写回
- **THEN** MUST NOT 再因 1 小时宽限保留旧 `nextAt`
- **AND** 该根漏记点 MUST 清空

#### Scenario: 关闭根仍进入展示裁定

- **WHEN** 某根推演已关闭，且该根仍有未来正 `nextAt`
- **THEN** 写回后的展示 `events` MUST 仍可含该根正 `nextAt`
- **AND** MUST NOT 仅因该根关闭而跳过该根的 1 小时裁定

### Requirement: python-prediction SHALL 提供只读模型运维状态

`python-prediction` MUST 提供按 `deviceNo` 查询的内部只读状态接口，并 MUST 校验与 train/infer 相同的内部密钥。查询 MUST NOT 训练、MUST NOT 推理、MUST NOT 写入或替换模型文件，MUST NOT 创建该宝宝模型目录。`trained` 为真 MUST 表示盘上存在可加载的当前版本在线模型。version 8 及更早的文件 MUST NOT 使 `trained` 为真。

#### Scenario: 无密钥拒绝

- **WHEN** 状态查询缺少有效内部密钥
- **THEN** prediction MUST 拒绝该请求

#### Scenario: 查询不写盘

- **WHEN** 运维侧按 `deviceNo` 查询尚无模型目录的宝宝
- **THEN** 响应 MUST 表明未完成
- **AND** MUST NOT 因此创建模型文件或目录

#### Scenario: 旧 MLP 文件不算已完成

- **WHEN** 盘上只有 version 8 或更早的在线模型文件且只读查询成功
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

- **WHEN** 盘上是 version 8 或更早的在线模型，或模型文件无法读取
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

### Requirement: Predict next channel SHALL match by eventId and MAY reverse-match parentEventName

When `predict_channel=next`, the service MUST load imminent pending from Go and match the spoken event primarily by `eventId` (including catalog leaf/root resolution as today). When the spoken event is a leaf and the pending item is its root, the service MUST also match that item's `leafEventId` when present. When no `eventId` or `leafEventId` match exists, and the spoken/catalog root event has a non-empty authoritative `name`, the service MUST attempt to match pending items whose optional `parentEventName` equals that name after trim. The service MUST accept items that omit `parentEventName` (legacy). The service MUST ignore `expectLeafTitle`.

#### Scenario: Child pending matched by eventId without leafTitle

- **WHEN** pending 项为根 `eventId`、含 `leafEventId` 指向该子、含 title、可选 parentEventName、无 expectLeafTitle，且用户所指事件 id 与该 `leafEventId` 对齐
- **THEN** 服务 MUST 能按 `leafEventId` 匹配并播报，MUST NOT 因缺 leafTitle 失败

#### Scenario: Root name reverse-matches child pending via parentEventName

- **WHEN** 用户话语解析到根事件（或根权威名），pending 中已有该根 `eventId` 项
- **THEN** 服务 MUST 命中该根项并播报，MUST NOT 因同时带 `leafEventId` 而判未命中

#### Scenario: Legacy root item without parentEventName

- **WHEN** pending 项无 parentEventName（旧客户端）
- **THEN** 服务 MUST 仍按 eventId 匹配，行为与今日根级兼容

## REMOVED Requirements

### Requirement: 推理特征 SHALL 包含夜间维额外特征

**Reason**: 用户要求去掉代码预先规定的夜间维度，改由模型根据历史钟点、用量与用时自学习昼夜节律。

**Migration**: 当次特征改为混合非预约历史事实、当前时刻与各用量用时最近已完成量；不再按 20:00–6:00 打夜间标或写入夜间槽。

### Requirement: 夜间维特征变更后 SHALL 重建旧模型

**Reason**: 夜间维不再作为当前特征，旧文件重建改由 version 8 作废要求覆盖。

**Migration**: 部署当前版本后，低于当前版本的模型按近窗重建；status 把 version 8 及更早报成未完成。
