# Spec Delta

## ADDED Requirements

### Requirement: 时刻头样本 SHALL 使用发生后查询点

时刻头训练样本的标签 MUST 为下一次真实 `startTime` 相对查询锚的剩余时间。若该叶上次发生与下一次发生之间还有其它混合记录，查询锚 MUST 使用这些记录的发生时刻，MUST NOT 只在上次发生瞬取样并把两次发生间隔当作唯一时刻样本。两次发生之间没有其它记录时，MAY 用上次发生时刻作查询锚，标签仍 MUST 是到下一次真实发生的剩余时间。推理 MUST 以当前时刻为查询锚，出口 `nextAt` MUST 还原为 unix 秒。

#### Scenario: 发生后的查询点给出剩余时间标签

- **WHEN** 配方奶 12:00 发生、下一次真实发生在 15:10，且 13:00 又记下一条其它非预约
- **THEN** 该次配方奶时刻样本 MUST 含查询锚为 13:00 的一条
- **AND** 该条标签 MUST 对准 15:10，MUST NOT 写成 15:10 减 12:00 的间隔

#### Scenario: 不得只在上次发生瞬取样

- **WHEN** 某叶相邻两次发生之间还记下过多条其它非预约，并完成重建学习
- **THEN** 该叶时刻头 MUST 使用这些发生后查询点
- **AND** MUST NOT 只收集查询锚等于上次发生时刻的间隔样本

### Requirement: Pro 卡面 SHALL 按根从叶子缓存挑胜出叶

Flutter Pro 预测页 MUST 仍按根拆成一张卡。该卡 MUST 在该根缓存条里取 `nextAt` 最早的叶子结果，展示其标题、上次发生、logo/色与 expect。有子且最早叶子为配方奶时，卡头标题 MUST 为「配方奶」。分组与关推演开关 MUST 仍按该根。预约卡 MUST 保持约定时刻。基础轨卡面 MUST NOT 改成同一套 Pro 叶子出口。

#### Scenario: 喂养卡显示最早叶子

- **WHEN** 喂养根缓存同时含配方奶与母乳，且配方奶 `nextAt` 更早
- **THEN** 该根卡 MUST 仍只有一张
- **AND** 卡头标题 MUST 为「配方奶」
- **AND** logo/色、上次发生与 expect MUST 跟配方奶

#### Scenario: 卡按 rootEventId 收集同根多叶

- **WHEN** Pro 快照含 `eventId` 为配方奶与母乳、`rootEventId` 均为喂养的两条
- **THEN** 客户端 MUST 用 `rootEventId` 把这两条都对上喂养根卡
- **AND** MUST NOT 因 `eventId` 不是根而丢掉其中任一条

#### Scenario: 无子睡眠卡仍用自身名

- **WHEN** 睡眠根无子且 Pro 给出该根本身结果
- **THEN** 该卡标题 MUST 仍为睡眠权威名
- **AND** `eventId` 与 `rootEventId` MUST 均为该睡眠根

### Requirement: version 9 在线模型 MUST 作废并按近窗重建

时刻头样本改为发生后查询点后，盘上 version 9 及更早的模型文件 MUST NOT 再当作可推理的当前在线模型。该宝宝非预约合计不少于 30 条时，下一次 train、infer 或 deliver MUST 按当时最近最多 1000 条非预约重建当前版本模型后再给出预测。重建完成前 MUST NOT 继续用旧权重输出 `nextAt` 或 expect。只读 status MUST NOT 把 version 9 文件报成已完成。

#### Scenario: 部署后 version 9 触发重建

- **WHEN** 盘上仍是 version 9 在线模型，且该宝宝非预约不少于 30 条，随后发生 train、infer 或 deliver
- **THEN** 系统 MUST 重建当前版本在线模型
- **AND** 成功响应中的 `nextAt` MUST 来自重建后的模型

#### Scenario: version 9 只读状态未完成

- **WHEN** 盘上仍是 version 9 在线模型且只读查询 status
- **THEN** `trained` MUST 为假
- **AND** 当下原因 MUST 能识别为旧模型
- **AND** MUST NOT 因此改写或删除该文件

## MODIFIED Requirements

### Requirement: 时刻头 SHALL 直接学习下一次完整时刻

按宝宝学习 MUST 让时刻头直接学习该叶子下一次真实发生的完整时刻。内部标签与推理 MUST 使用相对编码，出口 `nextAt` MUST 还原为与历史 `startTime` 相同的 unix 秒，且 MUST 与该叶子 `lastStart`、预约 `nextAt` 同一量级。系统 MUST NOT 再以间隔作为时刻头标签，MUST NOT 用上次发生时刻加间隔得到 `nextAt`。训练 MUST 使用该叶上次发生之后的查询锚。推理特征 MUST 包含当前时刻，MUST 包含各用量、用时事件最近一次已完成量，MUST 能看见昨夜开始的长睡即使随后已连续记下多条白天记录。用量头与用时头 MUST 仍直接学习该次用量或用时，并 MUST 使用与时刻头相同的最近已完成用量、用时。系统 MUST NOT 再构造夜间维槽。1 小时超时 MUST NOT 进入模型。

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

`python-prediction` 的 infer 与 deliver 在成功时 MUST 返回按事件分条的预测 JSON。有子时每个已发生且能给出未来时刻的叶子 MUST 各一条；无子的根 MUST 用自己。每条 MUST 显式带 `rootEventId`，MUST 只包含仍晚于当前时刻、且为 unix 秒量级的正 `nextAt`。给不出未来时刻，或给不出 unix 秒量级时刻的事件 MUST 省略。系统 MUST NOT 按根只留胜出叶。系统 MUST NOT 因该次 infer 或 deliver 写入 Pro pending、alerts、activeEtas 或展示快照，MUST NOT 由 Python PUBLISH `app:predict:pro:notify`。

#### Scenario: 过点后的原料不再带回旧点

- **WHEN** 某叶上次猜点已早于当前时刻，且模型给出更晚的下一次时刻
- **THEN** Python 成功响应 MUST 含该叶更晚的正 `nextAt`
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
- **THEN** 成功响应 MUST 省略该叶子条目
- **AND** MUST NOT 用中位数、亲和或默认间隔补一个 `nextAt`

#### Scenario: 有子根同时返回兄弟叶

- **WHEN** 喂养根下配方奶与母乳均已发生，且二者都能给出未来正 `nextAt`
- **THEN** 成功响应 MUST 同时含配方奶与母乳两条
- **AND** 每条 MUST 显式带 `rootEventId` 指向喂养

### Requirement: Go SHALL 按 1 小时裁定 nextAt 并写回 Pro 键

Go MUST 作为 Pro pending、alerts、activeEtas 与展示快照的唯一写者。写回前 MUST 读取上一份展示，并按叶子 `eventId` 裁定 `nextAt`：旧猜未超过 1 小时则留旧；`now - 旧 nextAt > 3600` 且 Python 给出未来时刻则用新；超过 1 小时且 Python 未给出该叶则省略。无旧猜而 Python 给出未来时刻 MUST 直接用新。该叶已有新发生时 MUST 立即作废旧猜。预约与 `activeEtas.expectEndAt` MUST NOT 套该滚动。换猜时 MUST 把旧猜记入该叶漏记点，最多 3 个。关闭根 MUST NOT 仅因开关从展示去掉其叶子。写回成功后 MUST PUBLISH `app:predict:pro:notify`。写回 MUST 保留叶子 `eventId`、`title`、`rootEventId` 与 expect。展示与 pending MUST 允许同根多叶同时存在。

#### Scenario: 未满 1 小时留旧猜

- **WHEN** 某叶旧 `nextAt` 已过点但尚未超过 1 小时，且该叶尚未记下新发生
- **THEN** 写回后的展示与 pending MUST 仍为该叶旧 `nextAt`
- **AND** MUST NOT 仅因 Python 已给出更晚时刻而提前换猜

#### Scenario: 超过 1 小时改用新猜

- **WHEN** 某叶旧 `nextAt` 已超过 1 小时仍未记下，且 Python 给出该叶未来正 `nextAt`
- **THEN** 写回 MUST 使用 Python 的新 `nextAt`
- **AND** 展示 MUST 带上被替换的旧猜作为该叶漏记点

#### Scenario: 真记下后立刻作废旧猜

- **WHEN** 配方奶在旧猜之后新增了一条真实发生并完成写回
- **THEN** MUST NOT 再因 1 小时宽限保留配方奶旧 `nextAt`
- **AND** 配方奶漏记点 MUST 清空
- **AND** 同根尚未记下的母乳条目 MUST 仍按自己的 1 小时规则裁定

#### Scenario: 关闭根仍进入展示裁定

- **WHEN** 某根推演已关闭，且该根下叶子仍有未来正 `nextAt`
- **THEN** 写回后的展示 `events` MUST 仍可含这些叶子正 `nextAt`
- **AND** MUST NOT 仅因该根关闭而跳过这些叶的 1 小时裁定

#### Scenario: 同根兄弟叶同时留在展示

- **WHEN** Python 同时给出配方奶与母乳的未来正 `nextAt`，且写回成功
- **THEN** 展示与 pending MUST 同时含这两条
- **AND** MUST NOT 因同属喂养根而只留更早的一条

### Requirement: Pro 出口 SHALL 覆盖推演开启且模型已给出正时刻的已发生桶

推理成功且模型已就绪时，对 ML 窗内已有真实发生的非预约事件，若该事件能给出仍晚于当前时刻的正 `nextAt`，系统 MUST 在 Python 预测 JSON 中给出该事件，MUST NOT 因所属根卡推演关闭而省略。有子时每个这样的叶子 MUST 各一条。系统 MUST NOT 因样本少于亲和门槛而省略已算出的正 `nextAt`。模型给不出未来时刻时 MUST 省略该事件，MUST NOT 用间隔中位数、亲和算法或默认间隔补时刻。窗内该事件从未发生时 MUST NOT 编造 `nextAt`。

#### Scenario: 开启且已发生的桶进入 Pro 结果

- **WHEN** 某非预约根或其子在 ML 窗内已有真实发生，所属根卡推演开启，且模型给出未来正 `nextAt`
- **THEN** 推理成功后的 JSON `events` MUST 含该事件正 `nextAt`
- **AND** MUST NOT 仅因发生次数少于基础轨亲和门槛而省略

#### Scenario: 非合并子桶分别覆盖

- **WHEN** 营养品根下 AD 与 3D 均在窗内发生过且模型均给出未来正 `nextAt`，AD 的 `nextAt` 更早，该根推演开启
- **THEN** JSON `events` MUST 同时含 AD 与 3D 两条
- **AND** 每条 `rootEventId` MUST 为该营养品根
- **AND** AD 的 `nextAt` MUST 等于 AD 自己给出的预测时刻

#### Scenario: 模型给不出正间隔则省略不补

- **WHEN** 某已发生事件的时刻头不可用或给不出晚于当前时刻的 `nextAt`
- **THEN** 系统 MUST 省略该事件
- **AND** MUST NOT 用中位数、亲和或默认间隔写入该事件 `nextAt`

#### Scenario: 关闭根仍进入 Python JSON

- **WHEN** 某非预约根或其子在 ML 窗内已有真实发生，所属根卡推演已关闭，且模型给出未来正 `nextAt`
- **THEN** 推理成功后的 JSON `events` MUST 仍含这些已发生事件的正 `nextAt`
- **AND** MUST NOT 仅因关闭集合读取失败而省略该事件或让本次推理失败

### Requirement: 关闭推演的根 SHALL 从 Pro 待办展示与预警拿掉

系统 MUST 按宝宝读取已存的关闭推演根 `eventId` 集合。Go 成功写 Pro 推送待办时，MUST 按条目 `rootEventId` 从 pending 中去掉这些根下的全部叶子结果。关闭的预约根 MUST NOT 再被合并进 Pro pending。展示快照 `events` 与 `alerts` MUST 保留这些根已算出的叶子结果。学习与推理样本 MUST 仍包含这些根的非预约历史。关闭集合缺失、为空、无法解析或读取失败时 MUST 视为全部根推演开启。进行中 `activeEtas` MUST NOT 仅因关推演而删除。

#### Scenario: 关闭非合并根拿掉全部子桶

- **WHEN** 用户关闭营养品根推演且 AD 与 3D 本可给出正 `nextAt`
- **THEN** 随后成功写入的 Pro pending MUST NOT 含 `rootEventId` 为该营养品根的任何叶子条目
- **AND** 展示 `events` MUST 仍可含这些叶子的正 `nextAt`

#### Scenario: 关闭根仍参与学习

- **WHEN** 某根推演已关闭，随后该宝宝新增一条该根下的非预约记录并完成写回
- **THEN** 系统 MUST 仍用该条做重建学习
- **AND** 写回后的展示 MUST 仍可含该关闭根下叶子的裁定结果
- **AND** Pro pending MUST 仍不含该关闭根对应叶子条目

#### Scenario: 重新打开后加回已算出的桶

- **WHEN** 用户重新打开某根推演，且展示快照已含该根下叶子的未来正 `nextAt`
- **THEN** 随后成功写回 MUST 把这些叶子正 `nextAt` 写回 Pro pending
- **AND** 展示 MUST NOT 要求先删再算才能再次给出这些叶子

#### Scenario: 关闭集合读失败按全部开启

- **WHEN** Go 写回时关闭集合 Redis 读取失败，且 Python 已返回可用预测 JSON
- **THEN** 系统 MUST 视为全部根推演开启并继续写回
- **AND** MUST NOT 仅因该次读取失败把展示标为失败

### Requirement: 学习 SHALL 使用混合历史且出口仍按今日桶

学习 MUST 让模型接触混合事件及其用量、用时，MUST NOT 以亲和钟点权重、月龄半衰期、直方图护栏、漏记追赶、夜间窗打标或 `mergePredict` 作为 Pro 预测规则。推理出口 MUST 按已发生事件分条：无子的根用该根自己的正 `nextAt`；有子时每个能给出未来时刻的叶子各一条，`eventId`/`title` MUST 为该叶，并 MUST 显式带 `rootEventId`。有把握时该条 MUST 可带该叶子自己的 expect。模型 MUST 能在学习中使用根下叶子的用量或用时。某事件无法给出未来正 `nextAt` 时 MUST 省略该事件，MUST NOT 伪造时刻。`nextAt` MUST 由时刻头直接给出的完整时刻还原为 unix 秒。系统 MUST NOT 再按间隔计算 `nextAt`。系统 MUST NOT 拆成小睡与夜睡两个出口。各用量、用时事件最近已完成量 MUST 作为额外特征，MUST NOT 替代混合历史。

#### Scenario: 合并根只出根时刻

- **WHEN** 喂养根下配方奶与母乳均已发生，且二者都能给出未来正 `nextAt`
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

- **WHEN** 模型直接给出的 `nextAt` 距当前时刻不足 60 秒但仍晚于当前时刻
- **THEN** 系统 MUST 按该时刻输出，或在无法给出可用未来时刻时省略该事件
- **AND** MUST NOT 把该时刻改写成当前之后整 60 秒

#### Scenario: 睡眠出口仍是同一桶

- **WHEN** 同一睡眠根在白天小睡后与傍晚分别推理成功
- **THEN** 两次 MUST 仍按该睡眠根给出正 `nextAt`
- **AND** MUST NOT 改成分别输出小睡根与夜睡根

#### Scenario: 合并根推理仍看见叶子最近量

- **WHEN** 喂养根下叶子已有最近配方奶用量或母乳用时，且推理成功
- **THEN** 这些叶子的时刻推理特征 MUST 仍含这些最近已完成量
- **AND** 出口 MUST 同时给出这些已发生叶子各自的结果

### Requirement: 在线学习 SHALL 使用可逐条更新的稳定估计器

按宝宝学习 MUST 使用能根据混合历史自学昼夜与时量的树模型。首训与 CUD 重建 MUST 仍走该估计器。系统 MUST NOT 再要求逐条 `partial_fit`，MUST NOT 继续用无法自学昼夜的线性头给出 Pro 预测。该估计器 MUST 在现有混合特征上保持稳定：出现按小时计的间隔、已过时长或偶发跨很多天的间隔时，首训或重建后仍 MUST 学到与该宝宝历史同一量级的时刻、用时与用量。

#### Scenario: 首训后即可按新估计器推理

- **WHEN** 宝宝非预约不少于 30 条且完成首训
- **THEN** 随后推理 MUST 使用该树模型估计器
- **AND** MUST 对仍能给出未来时刻的已发生事件返回正 `nextAt`

#### Scenario: 偶发长间隔后仍按稳定估计器出数

- **WHEN** 该宝宝混合窗含偶发跨很多天的间隔，且已完成当前版本首训或重建
- **THEN** 随后推理 MUST 仍使用该树模型估计器
- **AND** MUST 对仍能给出未来时刻的已发生事件返回正 `nextAt`

### Requirement: nextAt SHALL 与该桶已观察间隔同一量级

首训或重建后，若该叶子历史相邻发生间隔明显长于 1 分钟，推理给出的 `nextAt` MUST 与该叶子已观察节律同一量级。系统 MUST NOT 在多个事件上一律给出当前时刻之后整 60 秒。系统 MUST NOT 因时刻头爆炸而对多个已发生事件一律省略，也 MUST NOT 给出比 `lastStart` 多数个数量级的 `nextAt`。

#### Scenario: 常规喂养间隔不再是加一分钟

- **WHEN** 该宝宝睡眠或喂养间隔多为数小时，且在线模型已完成首训或重建并推理成功
- **THEN** 对应叶子的 `nextAt` MUST 明显晚于当前时刻之后 60 秒
- **AND** MUST NOT 对多个事件一律给出当前时刻之后整一分钟

#### Scenario: 重建后喂养睡眠桶重新出现

- **WHEN** 该宝宝喂养或睡眠间隔多为数小时，当前版本模型已按秒级 ML 窗重建并推理成功
- **THEN** 对应已发生叶子 MUST 给出与该节律同一量级的 unix 秒 `nextAt`
- **AND** MUST NOT 只留下预约项而没有任何机器学习事件

### Requirement: 非合并 expect SHALL 与已观察用时用量同一量级

用时、用量在有把握时 MUST 与该宝宝已观察用时、用量同一量级。叶子条目若带 expect，MUST 使用该叶子自己的 expect。已观察睡眠用时多为数十分钟到数小时时，MUST NOT 给出个位数秒。已观察配方奶用量多为数十到数百时，MUST NOT 给出个位数用量。

#### Scenario: 睡眠用时不再是个位数秒

- **WHEN** 睡眠已有多条已结束记录，用时多为数十分钟到数小时，且推理成功并带 duration expect
- **THEN** `expectDurationSec` MUST 与这些已观察用时同一量级
- **AND** MUST NOT 给出个位数秒

#### Scenario: 配方奶用量不再是个位数

- **WHEN** 配方奶已有多条用量记录，用量多为数十到数百，且推理成功并带 amount expect
- **THEN** `expectAmount` MUST 与这些已观察用量同一量级
- **AND** MUST NOT 给出个位数用量

### Requirement: 推理响应 SHALL 含 expect 与进行中 ETA

推理成功时，有把握的叶子条目 MUST 带与基础待办对齐的 expect 字段。对进行中用时，响应 MUST 含 `activeEtas` 项（`rootEventId`、`leafEventId`、`startAt`，有把握时正 `expectEndAt`）。单条输出 MUST 只取决于该宝宝在线模型与当前有效历史，MUST NOT 因单叶样本少而改走亲和回落。用时、用量 expect MUST 与该宝宝已观察用时、用量同一量级，MUST NOT 用个位数秒或个位数用量充数。进行中 `expectEndAt` MUST 按该用时 expect 计算。Pro MUST NOT 再因 `mergePredict` 而省略进行中的正 `expectEndAt`。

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

### Requirement: 推理结果含结构化节律告警

写回后的 Pro 告警 MUST 能为每个有风险的非预约事件附带结构化告警列表。每条 MUST 含 `level`、`eventId`、`code`、`message`。列表 MUST 可按重要性排序，供客户端展示最重要一条与全文。告警 `code` MUST 仅为节律偏离类，至少可出现 `long_gap` 与 `short_gap`。系统 MUST NOT 产出 `code=overdue`，MUST NOT 因当前时间已晚于 `nextAt` 而写入「已超过预计时刻」类预警。告警 MUST 按 Go 裁定后的展示 `nextAt` 计算。关闭推演根上的叶子告警 MUST 仍可留在展示快照中。

#### Scenario: 多条告警可排序

- **WHEN** 写回判定同一宝宝有不少于两条节律告警
- **THEN** 响应 MUST 给出可比较 `level` 的结构化列表
- **AND** MUST NOT 只返回无法拆分的整段自然语言而不带 `eventId`/`code`

#### Scenario: 过期不再出 overdue 预警

- **WHEN** 某开启推演叶的裁定后 `nextAt` 已早于当前时间
- **THEN** Pro `alerts` MUST NOT 含该叶 `code=overdue`
- **AND** 若同时存在间隔明显偏离，MAY 仍给出 `long_gap` 或 `short_gap`

#### Scenario: 关闭根告警仍留在展示

- **WHEN** 某根推演已关闭，且该根下某叶按裁定后展示 `nextAt` 仍构成节律告警
- **THEN** 展示快照 `alerts` MUST 仍可含该叶告警
- **AND** MUST NOT 仅因关推演而在写键前丢掉该条

### Requirement: python-prediction SHALL 提供只读模型运维状态

`python-prediction` MUST 提供按 `deviceNo` 查询的内部只读状态接口，并 MUST 校验与 train/infer 相同的内部密钥。查询 MUST NOT 训练、MUST NOT 推理、MUST NOT 写入或替换模型文件，MUST NOT 创建该宝宝模型目录。`trained` 为真 MUST 表示盘上存在可加载的当前版本在线模型。version 9 及更早的文件 MUST NOT 使 `trained` 为真。

#### Scenario: 无密钥拒绝

- **WHEN** 状态查询缺少有效内部密钥
- **THEN** prediction MUST 拒绝该请求

#### Scenario: 查询不写盘

- **WHEN** 运维侧按 `deviceNo` 查询尚无模型目录的宝宝
- **THEN** 响应 MUST 表明未完成
- **AND** MUST NOT 因此创建模型文件或目录

#### Scenario: 旧 MLP 文件不算已完成

- **WHEN** 盘上只有 version 9 或更早的在线模型文件且只读查询成功
- **THEN** `trained` MUST 为假
- **AND** MUST NOT 因此改写或删除该文件

### Requirement: Predict next channel SHALL match by eventId and MAY reverse-match parentEventName

When `predict_channel=next`, the service MUST load Go imminent pending and match by `eventId`. A spoken leaf MUST match that leaf `eventId` or legacy `leafEventId`. A spoken root MUST match `rootEventId` and pick the soonest future `nextAt`. If unmatched, the service MUST try root `parentEventName`. Legacy items MAY omit `parentEventName`. The service MUST ignore `expectLeafTitle`. 问叶子 MUST 用该叶缓存。问兄弟叶 MUST NOT 播报同根另一叶。叶子未命中 MUST NOT 回落到父根或胜出条。

#### Scenario: Child pending matched by eventId without leafTitle

- **WHEN** pending 项 `eventId` 指向配方奶、`rootEventId` 指向喂养、含 title、可选 parentEventName、无 expectLeafTitle，且用户所指事件 id 与该叶子 `eventId` 对齐
- **THEN** 服务 MUST 按该叶子 `eventId` 匹配并播报，MUST NOT 因缺 leafTitle 失败

#### Scenario: Root name reverse-matches child pending via parentEventName

- **WHEN** 用户话语解析到根事件（或根权威名），pending 中已有 `rootEventId` 为该根的叶子结果
- **THEN** 服务 MUST 命中该根下最近要发生的一条并播报，MUST NOT 因 `eventId` 是叶子而判未命中

#### Scenario: Legacy root item without parentEventName

- **WHEN** pending 项无 parentEventName（旧客户端）
- **THEN** 服务 MUST 仍按 `eventId`、`rootEventId` 或兼容的 `leafEventId` 匹配

#### Scenario: Asking sibling leaf does not speak current winner

- **WHEN** 喂养根 pending 同时含配方奶与母乳，用户问母乳下次何时
- **THEN** 服务 MUST 使用母乳自己的 `nextAt` 播报
- **AND** MUST NOT 把配方奶条目当作母乳命中
- **AND** MUST NOT 因叶子未命中而改口播报喂养根或配方奶

#### Scenario: Missing leaf does not fall back to parent winner

- **WHEN** 用户问母乳下次何时，且 Pro pending 没有母乳条目
- **THEN** 服务 MUST NOT 用同根配方奶或喂养根条目回答母乳
- **AND** MUST 按既有未命中路径处理，MUST NOT 把随后近 7 日结果称为 Pro 预测

### Requirement: Pro 出口 SHALL 按根给出胜出子

推理成功且模型已就绪时，Python 预测 JSON、写回后的展示与 pending MUST 按已发生且能给出未来时刻的非预约事件各给一条。无子的根 MUST 用该根自己的未来正 `nextAt`，`eventId` 与 `rootEventId` MUST 均为该根。有子时每个这样的叶子 MUST 各一条；该条 `eventId`、`title`、`lastStart`、`nextAt` 与 expect MUST 属于该叶子，`title` MUST 为该叶子权威名，MUST 显式带 `rootEventId` 指向所属根。有用量或用时把握时，该条 MUST 带该叶 expect。Pro MUST NOT 再按 `mergePredict` 决定出口形状。系统 MUST NOT 再按根只留胜出子。窗内该事件从未发生，或给不出未来时刻时，MUST 省略该事件。MAY 同时写出 `leafEventId` 且等于该条 `eventId`。

#### Scenario: 有子根给出胜出子时刻

- **WHEN** 喂养根下配方奶与母乳均已发生，且配方奶的未来 `nextAt` 早于母乳
- **THEN** JSON `events` MUST 同时含配方奶与母乳
- **AND** 配方奶条 `eventId` MUST 指向配方奶，`title` MUST 为「配方奶」
- **AND** 两条 MUST 显式带 `rootEventId` 指向喂养

#### Scenario: 原先合并根也可带 expect

- **WHEN** 喂养根目录标记为合并预测，配方奶用量有把握
- **THEN** 配方奶叶子条目 MUST 含正 `nextAt` 与 `rootEventId`
- **AND** MUST 可含 `expectKind=amount` 与正 `expectAmount`
- **AND** MUST NOT 因 `mergePredict=true` 而剥掉 expect

#### Scenario: 无子根预测自己

- **WHEN** 睡眠根无子，窗内已有睡眠发生，且模型给出未来正 `nextAt`
- **THEN** JSON `events` MUST 含该睡眠根正 `nextAt`
- **AND** 该条 `eventId` 与 `rootEventId` MUST 均为该睡眠根
- **AND** MUST NOT 要求另造一个子标识

#### Scenario: 胜出子并列时取更早

- **WHEN** 某根下两个已发生子给出同一最早未来 `nextAt`
- **THEN** JSON `events` MUST 同时含这两个叶子
- **AND** MUST NOT 只保留 `eventId` 较小的那一个
