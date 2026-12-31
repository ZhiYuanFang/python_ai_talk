# Spec Delta

## ADDED Requirements

### Requirement: 时刻头样本 SHALL 只在该叶发生时取样

时刻头训练 MUST 只在该叶自己被记下时收集样本。查询锚 MUST 为该条开始时刻，标签 MUST 为该叶下一次真实开始相对该锚的剩余时间。系统 MUST NOT 再在该叶两次发生之间的其它混合记录上给该叶收集时刻样本。内部仍 MUST 使用相对编码，出口 `nextAt` MUST 还原为 unix 秒。

#### Scenario: 只收集该叶自己的发生点

- **WHEN** 配方奶 12:00 发生、下一次真实发生在 15:10，且 13:00 又记下一条其它非预约
- **THEN** 该次配方奶时刻样本 MUST 含查询锚为 12:00 的一条
- **AND** 该条标签 MUST 对准 15:10
- **AND** MUST NOT 再收集查询锚为 13:00 的配方奶时刻样本

#### Scenario: 其它叶发生不给该叶取样

- **WHEN** 某叶相邻两次发生之间还记下过多条其它非预约，并完成重建学习
- **THEN** 该叶时刻头 MUST 只使用该叶自己发生时的查询点
- **AND** MUST NOT 把其它叶的发生时刻当作该叶时刻样本查询锚

### Requirement: 过点后 SHALL 继续持有该叶上次开始算出的点

某叶按上次开始算出的正 `nextAt` 若已早于当前墙钟，且该叶尚未再次记下，系统 MUST 继续给出这一个 `nextAt`。系统 MUST NOT 因过点改猜更晚时刻，MUST NOT 仅因过点省略该叶。该叶再次记下使 `lastStart` 变大，或删除、改早使 `lastStart` 回退后，MUST 改用新的上次开始重新计算。

#### Scenario: 过点后仍返回原猜点

- **WHEN** 某叶上次开始算出的 `nextAt` 为 12-31 23:18，当前墙钟已到次日 00:10，且该叶尚未再次记下
- **THEN** Python 成功响应与随后写回的展示、pending MUST 仍含该叶 `nextAt` 23:18
- **AND** MUST NOT 改成更晚的新猜点
- **AND** MUST NOT 仅因该点已过墙钟而省略该叶

#### Scenario: 再次记下后才换点

- **WHEN** 该叶在旧猜点过点后新增了一条真实发生并完成写回
- **THEN** 系统 MUST 用新的上次开始重新给出该叶 `nextAt`
- **AND** MUST NOT 继续拿着记下前的旧猜点

### Requirement: version 11 在线模型 MUST 作废并按近窗重建

时刻样本改为只在该叶发生时取样后，盘上 version 11 及更早的模型文件 MUST NOT 再当作可推理的当前在线模型。该宝宝非预约合计不少于 30 条时，下一次 train、infer 或 deliver MUST 按当时最近最多 1000 条非预约重建当前版本模型后再给出预测。重建完成前 MUST NOT 继续用旧权重输出 `nextAt` 或 expect。只读 status MUST NOT 把 version 11 文件报成已完成。

#### Scenario: 部署后 version 11 触发重建

- **WHEN** 盘上仍是 version 11 在线模型，且该宝宝非预约不少于 30 条，随后发生 train、infer 或 deliver
- **THEN** 系统 MUST 重建当前版本在线模型
- **AND** 成功响应中的 `nextAt` MUST 来自重建后的模型

#### Scenario: version 11 只读状态未完成

- **WHEN** 盘上仍是 version 11 在线模型且只读查询 status
- **THEN** `trained` MUST 为假
- **AND** 当下原因 MUST 能识别为旧模型
- **AND** MUST NOT 因此改写或删除该文件

## MODIFIED Requirements

### Requirement: 时刻头 SHALL 直接学习下一次完整时刻

按宝宝学习 MUST 让时刻头直接学习该叶子下一次真实发生的完整时刻。内部标签与推理 MUST 使用相对编码，出口 `nextAt` MUST 还原为与历史 `startTime` 相同的 unix 秒，且 MUST 与该叶子 `lastStart`、预约 `nextAt` 同一量级。时刻头标签 MUST 为从该叶上次开始到下一次真实发生的剩余时间。出口 `nextAt` MUST 由该叶上次开始加上该剩余时间还原。系统 MUST NOT 用观察间隔中位数、亲和或默认间隔补 `nextAt`。推理查询锚 MUST 为该叶自己的上次开始。推理特征 MUST 包含该叶上次开始时刻，MUST 包含各用量、用时事件最近一次已完成量，MUST 能看见昨夜开始的长睡即使随后已连续记下多条白天记录。用量头与用时头 MUST 仍直接学习该次用量或用时，并 MUST 使用与时刻头相同的最近已完成用量、用时。系统 MUST NOT 再构造夜间维槽。系统 MUST NOT 用墙钟现在作为时刻头查询锚。1 小时超时 MUST NOT 进入模型。

#### Scenario: 出口是完整时刻秒

- **WHEN** 某已发生非预约叶子推理成功并给出正 `nextAt`
- **THEN** 该 `nextAt` MUST 为 unix 秒
- **AND** MUST NOT 先输出间隔再由调用方加成时刻
- **AND** MUST 与该条 `lastStart` 同为 unix 秒量级

#### Scenario: 推理看见当前时刻

- **WHEN** 同一宝宝该叶 `lastStart` 与混合历史都未变，仅查询墙钟从上午变到下午后再次推理
- **THEN** 时刻头 MUST 使用该叶上次开始作为查询锚
- **AND** 两次查询 MUST 给出同一个 `nextAt`
- **AND** MUST NOT 因墙钟已到下午而改用当前时刻作为查询锚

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

`python-prediction` 的 infer 与 deliver 在成功时 MUST 返回按事件分条的预测 JSON。有子时每个已发生且能给出正 `nextAt` 的叶子 MUST 各一条；无子的根 MUST 用自己。每条 MUST 显式带 `rootEventId`。`nextAt` MUST 为 unix 秒量级，且 MUST 晚于该叶 `lastStart`。系统 MUST 继续返回已早于当前墙钟、但仍晚于该叶 `lastStart` 的 `nextAt`。给不出晚于该叶 `lastStart` 的时刻，或给不出 unix 秒量级时刻的事件 MUST 省略。系统 MUST NOT 按根只留胜出叶。系统 MUST NOT 因该次 infer 或 deliver 写入 Pro pending、alerts、activeEtas 或展示快照，MUST NOT 由 Python PUBLISH `app:predict:pro:notify`。

#### Scenario: 过点后的原料不再带回旧点

- **WHEN** 某叶上次开始算出的猜点已早于当前墙钟，且该叶尚未再次记下
- **THEN** Python 成功响应 MUST 仍含该叶这一个正 `nextAt`
- **AND** MUST NOT 改成更晚的下一次时刻
- **AND** MUST NOT 把该过点猜省略掉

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
- **THEN** 成功响应 MUST 省略该叶子条目
- **AND** MUST NOT 用中位数、亲和或默认间隔补一个 `nextAt`

#### Scenario: 有子根同时返回兄弟叶

- **WHEN** 喂养根下配方奶与母乳均已发生，且二者都能给出晚于各自 `lastStart` 的正 `nextAt`
- **THEN** 成功响应 MUST 同时含配方奶与母乳两条
- **AND** 每条 MUST 显式带 `rootEventId` 指向喂养

### Requirement: 混合尺度特征下时刻头 SHALL 仍给出历史量级时刻

首训或重建后，时刻头 MUST 在现有混合特征上给出可还原为 unix 秒的 `nextAt`，且该点 MUST 晚于该叶 `lastStart`。特征中同时存在接近 0 到 1 的钟点维、按小时计的间隔与已过时长，以及偶发跨很多天的间隔时，系统 MUST NOT 把时刻头训成非 unix 秒量级，MUST NOT 因此对全部已发生非预约叶一律省略。给不出合法时刻的叶 MUST 省略，MUST NOT 用中位数、亲和、默认间隔或截断爆炸值补时刻。已早于当前墙钟但仍晚于该叶 `lastStart` 的点 MUST 仍可出口。

#### Scenario: 含跨天长间隔的窗重建后仍给出 unix 秒时刻

- **WHEN** 该宝宝 ML 窗内时刻已是 unix 秒，且至少一叶相邻发生间隔达到数十天，随后完成当前版本首训或重建并推理成功
- **THEN** 成功响应 MUST 含至少一个已发生非预约叶的正 `nextAt`
- **AND** 这些 `nextAt` MUST 为与该叶 `lastStart` 同一量级的 unix 秒
- **AND** MUST NOT 对全部已发生非预约叶一律省略

#### Scenario: 爆炸偏移不得补点

- **WHEN** 某叶子时刻头给出的值无法还原为晚于该叶 `lastStart` 的 unix 秒
- **THEN** 系统 MUST 省略该叶子条目
- **AND** MUST NOT 用中位数、亲和、默认间隔或截断后的数字写入该叶 `nextAt`

### Requirement: 非 unix 秒 nextAt MUST NOT 进入 1 小时留旧

Go 写回时，旧猜或 Python 给出的 `nextAt` 若不是与当前 unix 秒同一量级，MUST 视为无效。无效旧猜 MUST 立即作废，MUST NOT 写入展示或 pending。无效新值 MUST 视为该叶未给出。系统 MUST NOT 把无效 `nextAt` 写入 pending、展示或叫醒。系统 MUST NOT 再套 1 小时留旧，MUST NOT 写入 `missedTips`。

#### Scenario: 非 unix 秒旧猜立即作废

- **WHEN** 某叶上一份展示 `nextAt` 不是与当前时刻同一量级的 unix 秒，且该叶尚未记下新发生
- **THEN** 写回 MUST 立即作废该旧 `nextAt`
- **AND** 若 Python 给出 unix 秒量级且晚于该叶 `lastStart` 的 `nextAt`，写回 MUST 改用该新值
- **AND** MUST NOT 把该非 unix 秒旧猜写入展示漏记点

#### Scenario: 非 unix 秒新值不得写回

- **WHEN** Python 某叶返回的正 `nextAt` 不是与当前时刻同一量级的 unix 秒
- **THEN** Go MUST 视为该叶本次未给出时刻
- **AND** MUST NOT 把该值写入 pending、展示或叫醒

### Requirement: Go SHALL 按 1 小时裁定 nextAt 并写回 Pro 键

Go MUST 作为 Pro pending、alerts、activeEtas 与展示快照的唯一写者。写回前 MUST 读取上一份展示，并按叶子 `eventId` 写回 `nextAt`。Python 给出晚于该叶 `lastStart` 的 unix 秒 `nextAt` 时，写回 MUST 采用本次 `nextAt` 与 expect，即使该点已早于当前墙钟。该叶 `lastStart` 变大或变小时，MUST 立即改用本次结果。Python 未给出该叶时 MUST 省略该叶。系统 MUST NOT 再按 1 小时留旧，MUST NOT 因过点改用更晚猜点。预约与 `activeEtas.expectEndAt` MUST NOT 套该滚动。写回 MUST NOT 生成、追加或保留漏记点。关闭推演根 MUST NOT 仅因开关从展示快照去掉。写回成功后 MUST PUBLISH `app:predict:pro:notify`。写回 MUST 保留叶子 `eventId`、`title`、`rootEventId` 与 expect。

#### Scenario: 未满 1 小时留旧猜

- **WHEN** 某叶 Python 给出的 `nextAt` 已早于当前墙钟但仍晚于该叶 `lastStart`，且该叶尚未再次记下
- **THEN** 写回后的展示与 pending MUST 仍为该 `nextAt`
- **AND** MUST NOT 仅因过点改用更晚时刻或省略该叶

#### Scenario: 超过 1 小时改用新猜

- **WHEN** 某叶旧 `nextAt` 已过点超过 1 小时仍未记下，且 Python 仍给出该叶按上次开始算出的同一 `nextAt`
- **THEN** 写回 MUST 继续使用这一个 `nextAt`
- **AND** 展示 MUST NOT 带漏记点
- **AND** MUST NOT 因超过 1 小时改用更晚猜点

#### Scenario: 真记下后立刻作废旧猜

- **WHEN** 配方奶在旧猜之后新增了一条真实发生并完成写回
- **THEN** 写回 MUST 使用本次按新 `lastStart` 算出的 `nextAt`
- **AND** 展示 MUST NOT 再含配方奶漏记点

#### Scenario: 关闭根仍进入展示裁定

- **WHEN** 某根推演已关闭，且该根下已发生叶子仍有晚于其 `lastStart` 的正 `nextAt`
- **THEN** 写回后的展示 `events` MUST 仍可含该叶正 `nextAt`
- **AND** MUST NOT 仅因该根关闭而跳过该叶写回

#### Scenario: lastStart 回退后立刻换猜

- **WHEN** 该叶本次 `lastStart` 小于上次展示中的 `lastStart`，且 Python 给出晚于新 `lastStart` 的正 `nextAt`
- **THEN** 写回 MUST 使用本次 `nextAt` 与 expect
- **AND** MUST NOT 继续留下回退前的旧猜
- **AND** MUST NOT 把旧猜写入漏记点

### Requirement: 刷新 Pro 快照 SHALL 先回旧展示再异步写回

`GET` Pro 快照时，Go MUST 先返回当前 Redis 展示。随后 MUST 异步向 Python 取当前预测，按本次叶子结果写回，再经 SSE 通知前端。没人打开 App 且无 CUD、关推演、ensure 或切轨时，系统 MUST NOT 仅因墙钟推移主动重算。

#### Scenario: 刷新先看到旧缓存

- **WHEN** 已选用 Pro 的客户端请求快照且 Redis 仍有上一份展示
- **THEN** 该次 GET MUST 先返回这份旧展示
- **AND** MUST NOT 等待本次 Python 推理完成才返回

#### Scenario: 无人刷新不因满小时重算

- **WHEN** 某叶猜点已过墙钟，且没有快照刷新、CUD、关推演、ensure 或切轨
- **THEN** 系统 MUST NOT 仅因墙钟推移或满 1 小时改写 Pro 键

### Requirement: Pro 出口 SHALL 覆盖推演开启且模型已给出正时刻的已发生桶

推理成功且模型已就绪时，对 ML 窗内已有真实发生的非预约叶，若该叶能给出晚于其 `lastStart` 的正 `nextAt`，系统 MUST 在 Python 预测 JSON 中给出该叶，MUST NOT 因所属根卡推演关闭而省略。有子时每个能给出该点的叶子 MUST 各一条。系统 MUST NOT 因样本少于亲和门槛而省略已算出的正 `nextAt`。模型给不出晚于该叶 `lastStart` 的时刻时 MUST 省略该叶，MUST NOT 用间隔中位数、亲和算法或默认间隔补时刻。窗内该叶从未发生时 MUST NOT 编造 `nextAt`。已早于当前墙钟的该点 MUST 仍可出口。

#### Scenario: 开启且已发生的桶进入 Pro 结果

- **WHEN** 某非预约叶在 ML 窗内已有真实发生，所属根卡推演开启，且模型给出晚于该叶 `lastStart` 的正 `nextAt`
- **THEN** 推理成功后的 JSON `events` MUST 含该叶正 `nextAt`
- **AND** MUST NOT 仅因发生次数少于基础轨亲和门槛而省略

#### Scenario: 非合并子桶分别覆盖

- **WHEN** 营养品根下 AD 与 3D 均在窗内发生过且模型均给出晚于各自 `lastStart` 的正 `nextAt`，AD 的 `nextAt` 更早，该根推演开启
- **THEN** JSON `events` MUST 同时含 AD 与 3D
- **AND** 每条 `nextAt` MUST 等于该叶自己给出的预测时刻

#### Scenario: 模型给不出正间隔则省略不补

- **WHEN** 某已发生叶的时刻头不可用或给不出晚于该叶 `lastStart` 的 `nextAt`
- **THEN** 系统 MUST 省略该叶
- **AND** MUST NOT 用中位数、亲和或默认间隔写入该叶 `nextAt`

#### Scenario: 关闭根仍进入 Python JSON

- **WHEN** 某非预约叶在 ML 窗内已有真实发生，所属根卡推演已关闭，且模型给出晚于该叶 `lastStart` 的正 `nextAt`
- **THEN** 推理成功后的 JSON `events` MUST 仍含该叶正 `nextAt`
- **AND** MUST NOT 仅因关闭集合读取失败而省略该叶或让本次推理失败

### Requirement: nextAt SHALL 与该桶已观察间隔同一量级

首训或重建后，若该叶子历史相邻发生间隔明显长于 1 分钟，推理给出的 `nextAt` MUST 与该叶子已观察节律同一量级。该点 MUST 晚于该叶 `lastStart`。系统 MUST NOT 在多个叶上一律给出当前时刻之后整 60 秒。系统 MUST NOT 因时刻头爆炸而对多个已发生叶一律省略，也 MUST NOT 给出比 `lastStart` 多数个数量级的 `nextAt`。已过墙钟但仍符合该叶节律的点 MUST 仍可给出。

#### Scenario: 常规喂养间隔不再是加一分钟

- **WHEN** 该宝宝睡眠或喂养间隔多为数小时，且在线模型已完成首训或重建并推理成功
- **THEN** 对应叶的 `nextAt` MUST 明显晚于该叶 `lastStart` 之后 60 秒
- **AND** MUST NOT 对多个叶一律给出当前时刻之后整一分钟

#### Scenario: 重建后喂养睡眠桶重新出现

- **WHEN** 该宝宝喂养或睡眠间隔多为数小时，当前版本模型已按秒级 ML 窗重建并推理成功
- **THEN** 对应已发生叶 MUST 给出与该节律同一量级的 unix 秒 `nextAt`
- **AND** MUST NOT 只留下预约项而没有任何机器学习叶

### Requirement: 学习 SHALL 使用混合历史且出口仍按今日桶

学习 MUST 让模型接触混合事件及其用量、用时，MUST NOT 以亲和钟点权重、月龄半衰期、直方图护栏、漏记追赶、夜间窗打标或 `mergePredict` 作为 Pro 预测规则。推理出口 MUST 按已发生事件分条：无子的根用该根自己的正 `nextAt`；有子时每个能给出晚于其 `lastStart` 的正时刻的叶子各一条，`eventId`/`title` MUST 为该叶，并 MUST 显式带 `rootEventId`。有把握时该条 MUST 可带该叶子自己的 expect。模型 MUST 能在学习中使用根下叶子的用量或用时。某事件无法给出晚于其 `lastStart` 的正 `nextAt` 时 MUST 省略该事件，MUST NOT 伪造时刻。`nextAt` MUST 由时刻头给出的剩余时间从该叶上次开始还原为 unix 秒。系统 MUST NOT 用观察间隔中位数补 `nextAt`。系统 MUST NOT 拆成小睡与夜睡两个出口。各用量、用时事件最近已完成量 MUST 作为额外特征，MUST NOT 替代混合历史。

#### Scenario: 合并根只出根时刻

- **WHEN** 喂养根下配方奶与母乳均已发生，且二者都能给出晚于各自 `lastStart` 的正 `nextAt`
- **THEN** JSON `events` MUST 同时含配方奶与母乳
- **AND** 配方奶条 `eventId` 与 `title` MUST 为配方奶，并 MUST 带 `rootEventId` 指向喂养
- **AND** MUST NOT 只留更早的那一条

#### Scenario: 合并学习仍可见叶子量

- **WHEN** 喂养根下存在配方奶用量与母乳时长记录并完成学习
- **THEN** 学习过程 MUST 能使用这些叶子量
- **AND** 出口 MUST 按各已发生叶子分别给出

#### Scenario: 非合并可带 expect

- **WHEN** 配方奶推理成功且用量有把握
- **THEN** 该叶子条目 MUST 含正 `nextAt`、`expectKind=amount` 与正 `expectAmount`

#### Scenario: 不足六十秒的正间隔不得改写成一分钟

- **WHEN** 模型直接给出的 `nextAt` 距该叶 `lastStart` 不足 60 秒但仍晚于该叶 `lastStart`
- **THEN** 系统 MUST 按该时刻输出，或在无法给出可用时刻时省略该事件
- **AND** MUST NOT 把该时刻改写成当前之后整 60 秒

#### Scenario: 睡眠出口仍是同一桶

- **WHEN** 同一睡眠根在白天小睡后与傍晚分别推理成功
- **THEN** 两次 MUST 仍按该睡眠根给出正 `nextAt`
- **AND** MUST NOT 改成分别输出小睡根与夜睡根

#### Scenario: 合并根推理仍看见叶子最近量

- **WHEN** 喂养根下叶子已有最近配方奶用量或母乳用时，且推理成功
- **THEN** 这些叶子的时刻推理特征 MUST 仍含这些最近已完成量
- **AND** 出口 MUST 同时给出这些已发生叶子各自的结果

### Requirement: 推理响应 SHALL 含 expect 与进行中 ETA

推理成功时，有把握的叶子条目 MUST 带与基础待办对齐的 expect 字段。下一次用时与用量 MUST 按该叶本次 `nextAt` 取特征。对进行中用时，响应 MUST 含 `activeEtas` 项（`rootEventId`、`leafEventId`、`startAt`，有把握时正 `expectEndAt`）。进行中 ETA MUST 仍按当前墙钟估计尚未结束的用时。单叶输出 MUST 只取决于该宝宝在线模型与当前有效历史，MUST NOT 因单叶样本少而改走亲和回落。用时、用量 expect MUST 与该宝宝已观察用时、用量同一量级，MUST NOT 用个位数秒或个位数用量充数。进行中 `expectEndAt` MUST 按该用时 expect 计算。Pro MUST NOT 再因 `mergePredict` 而省略进行中的正 `expectEndAt`。

#### Scenario: 非合并推理带 expect

- **WHEN** 睡眠推理成功且用时有把握
- **THEN** 该条 MUST 含 `eventId`、正 `nextAt`、`expectKind=duration` 与正 `expectDurationSec`
- **AND** 当已观察睡眠用时多为数十分钟到数小时时，`expectDurationSec` MUST NOT 为个位数秒

#### Scenario: 下一次用量按预测开始时刻

- **WHEN** 配方奶推理成功并给出正 `nextAt` 与 amount expect
- **THEN** 该次用量特征 MUST 使用该 `nextAt` 作为查询锚
- **AND** MUST NOT 使用当前墙钟时刻作为该次下一次用量的查询锚

#### Scenario: 非合并进行中给出预计结束

- **WHEN** 睡眠正在计时且该叶用时预测可用
- **THEN** `activeEtas` MUST 含该进行中项及正 `expectEndAt`
- **AND** 当已观察睡眠用时多为数十分钟到数小时时，`expectEndAt` MUST NOT 只比 `startAt` 晚个位数秒
- **AND** 该次进行中用时特征 MUST 仍使用当前墙钟

#### Scenario: 原先合并根进行中也可给预计结束

- **WHEN** 喂养根目录标记为合并预测，母乳正在计时且该叶用时预测可用
- **THEN** `activeEtas` MUST 仍可含该进行中项及正 `expectEndAt`
- **AND** MUST NOT 仅因该根曾标记合并预测而省略预计结束

### Requirement: Pro 出口 SHALL 按根给出胜出子

推理成功且模型已就绪时，Python 预测 JSON、写回后的展示与 pending MUST 按已发生叶子分条。无子的根 MUST 用该根自己的、晚于其 `lastStart` 的正 `nextAt`。有子时每个能给出晚于其 `lastStart` 的正时刻的叶子 MUST 各一条，并 MUST 带 `leafEventId` 与 `rootEventId`。该叶有用量或用时把握时，该条 MUST 带该叶 expect。Pro MUST NOT 再按 `mergePredict` 决定出口形状。窗内该叶从未发生，或给不出晚于其 `lastStart` 的时刻时，MUST 省略该叶。已早于当前墙钟但仍晚于该叶 `lastStart` 的点 MUST 仍可给出。卡面仍可按根收集后展示最早叶。

#### Scenario: 有子根给出胜出子时刻

- **WHEN** 喂养根下配方奶与母乳均已发生，且配方奶的 `nextAt` 早于母乳
- **THEN** JSON `events` MUST 同时含配方奶与母乳
- **AND** 配方奶条 `nextAt` MUST 等于配方奶自己给出的预测时刻
- **AND** 该条 MUST 含 `leafEventId` 指向配方奶

#### Scenario: 原先合并根也可带 expect

- **WHEN** 喂养根目录标记为合并预测，配方奶用量有把握
- **THEN** 该叶条目 MUST 含正 `nextAt`
- **AND** MUST 可含 `expectKind=amount` 与正 `expectAmount`
- **AND** MUST NOT 因 `mergePredict=true` 而剥掉 expect

#### Scenario: 无子根预测自己

- **WHEN** 睡眠根无子，窗内已有睡眠发生，且模型给出晚于该叶 `lastStart` 的正 `nextAt`
- **THEN** JSON `events` MUST 含该睡眠根正 `nextAt`
- **AND** MUST NOT 要求另造一个子标识

#### Scenario: 胜出子并列时取更早

- **WHEN** 某根下两个已发生子给出同一最早 `nextAt`
- **THEN** 卡面 MUST 仍可只展示其中一个胜出子
- **AND** MUST 取 `leafEventId` 较小的那一个
- **AND** JSON 与 pending MUST 仍可同时保留这两条子结果
