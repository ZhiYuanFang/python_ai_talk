# Spec Delta

## ADDED Requirements

### Requirement: Pro 卡面 SHALL 跟胜出叶子展示

Flutter Pro 预测页 MUST 仍按根拆成一张卡。该卡 MUST 用该根对应胜出叶子结果展示标题、上次发生、logo/色与 expect。有子且胜出叶子为配方奶时，卡头标题 MUST 为「配方奶」。系统 MUST NOT 再用根权威名作为该卡标题。分组与关推演开关 MUST 仍按该根。预约卡 MUST 保持约定时刻。基础轨卡面 MUST NOT 因本变更改成同一套 Pro 叶子出口。

#### Scenario: 喂养卡标题改为配方奶

- **WHEN** 喂养根胜出叶子为配方奶，Pro 快照已写回该根一条叶子结果
- **THEN** 该根卡头标题 MUST 为「配方奶」
- **AND** MUST NOT 仍显示「喂养」
- **AND** 该卡 logo/色、上次发生与 expect MUST 跟配方奶

#### Scenario: 卡仍按根对上快照

- **WHEN** Pro 快照某条 `eventId` 为配方奶且 `rootEventId` 为喂养
- **THEN** 客户端 MUST 用 `rootEventId` 把该条对上喂养根卡
- **AND** MUST NOT 因 `eventId` 不是根而丢掉该卡结果

#### Scenario: 无子睡眠卡仍用自身名

- **WHEN** 睡眠根无子且 Pro 给出该根本身结果
- **THEN** 该卡标题 MUST 仍为睡眠权威名
- **AND** `eventId` 与 `rootEventId` MUST 均为该睡眠根

## MODIFIED Requirements

### Requirement: Pro 出口 SHALL 按根给出胜出子

推理成功且模型已就绪时，Python 预测 JSON、写回后的展示与 pending MUST 每个非预约根至多一条，且该条 MUST 是胜出叶子自己的结果。无子的根 MUST 用该根自己的未来正 `nextAt`，`eventId` 与 `rootEventId` MUST 均为该根。有子的根 MUST 在已发生且能给出未来时刻的子里，取 `nextAt` 最早的胜出子；该条 `eventId`、`title`、`lastStart`、`nextAt` 与 expect MUST 属于该叶子，`title` MUST 为该叶子权威名，MUST 显式带 `rootEventId` 指向所属根。胜出子有用量或用时把握时，该条 MUST 带该子 expect。Pro MUST NOT 再按 `mergePredict` 决定出口形状。窗内该根及其子均从未发生，或没有子能给出未来时刻时，MUST 省略该根。系统 MUST NOT 再把有子根的 `eventId` 或 `title` 改写成根。MAY 同时写出 `leafEventId` 且等于该条 `eventId`。

#### Scenario: 有子根给出胜出子时刻

- **WHEN** 喂养根下配方奶与母乳均已发生，且配方奶的未来 `nextAt` 早于母乳
- **THEN** JSON `events` MUST 只含该喂养根对应的一条
- **AND** 该条 `eventId` MUST 指向配方奶，`title` MUST 为「配方奶」
- **AND** 该条 MUST 显式带 `rootEventId` 指向喂养
- **AND** 该条 `nextAt` MUST 等于配方奶自己给出的预测时刻

#### Scenario: 原先合并根也可带 expect

- **WHEN** 喂养根目录标记为合并预测，胜出子为配方奶且用量有把握
- **THEN** 该叶子条目 MUST 含正 `nextAt` 与 `rootEventId`
- **AND** MUST 可含 `expectKind=amount` 与正 `expectAmount`
- **AND** MUST NOT 因 `mergePredict=true` 而剥掉 expect

#### Scenario: 无子根预测自己

- **WHEN** 睡眠根无子，窗内已有睡眠发生，且模型给出未来正 `nextAt`
- **THEN** JSON `events` MUST 含该睡眠根正 `nextAt`
- **AND** 该条 `eventId` 与 `rootEventId` MUST 均为该睡眠根
- **AND** MUST NOT 要求另造一个子标识

#### Scenario: 胜出子并列时取更早

- **WHEN** 某根下两个已发生子给出同一最早未来 `nextAt`
- **THEN** 该根 MUST 只给出一条叶子结果
- **AND** MUST 取 `eventId` 较小的那一个胜出子

### Requirement: Python 推理 SHALL 只返回当前之后的预测 JSON

`python-prediction` 的 infer 与 deliver 在成功时 MUST 返回按根至多一条的胜出叶子预测 JSON，每条 MUST 显式带 `rootEventId`，MUST 只包含仍晚于当前时刻、且为 unix 秒量级的正 `nextAt`。给不出未来时刻，或给不出 unix 秒量级时刻的根 MUST 省略。系统 MUST NOT 因该次 infer 或 deliver 写入 Pro pending、alerts、activeEtas 或展示快照，MUST NOT 由 Python PUBLISH `app:predict:pro:notify`。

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
- **THEN** 成功响应 MUST 省略依赖该叶子的该根条目
- **AND** MUST NOT 用中位数、亲和或默认间隔补一个 `nextAt`

### Requirement: 出口时间点 SHALL 与 lastStart 同为 unix 秒

推理成功给出的 `nextAt`、`lastStart`、`startAt` 与正 `expectEndAt` MUST 为与该叶子 `lastStart` 及预约 `nextAt` 相同格式的 unix 秒，MUST 与当前时刻同一量级。有子根胜出叶子条目的 `lastStart` MUST 为该胜出子自己的最近发生时刻。`medianSec` 与正 `expectDurationSec` MUST 为秒级时长。系统 MUST NOT 返回毫秒、微秒或模型爆炸后的非秒级时间点或时长。

#### Scenario: 机器学习 nextAt 与 lastStart 同格式

- **WHEN** 某已发生非预约根推理成功并给出正 `nextAt` 与 `lastStart`
- **THEN** 该 `nextAt` 与 `lastStart` MUST 同为 unix 秒
- **AND** `nextAt` MUST NOT 比 `lastStart` 多数个数量级

#### Scenario: 进行中结束时刻也是 unix 秒

- **WHEN** 进行中用时计时给出正 `expectEndAt`
- **THEN** `startAt` 与 `expectEndAt` MUST 同为 unix 秒
- **AND** MUST NOT 把秒级 `startAt` 加上非秒级用时得到结束时刻

### Requirement: Go SHALL 按 1 小时裁定 nextAt 并写回 Pro 键

Go MUST 作为 Pro pending、alerts、activeEtas 与展示快照的唯一写者。写回前 MUST 读取上一份展示，并按 `rootEventId` 裁定 `nextAt`：旧猜仍未超过 1 小时则留旧；`now - 旧 nextAt > 3600` 且 Python 给出未来时刻则用新；超过 1 小时且 Python 未给出该根则省略。无旧猜而 Python 给出未来时刻 MUST 直接用新。该根自上次写回后已有新的真实发生时，MUST 立即作废旧猜。预约 MUST NOT 套该滚动。`activeEtas.expectEndAt` MUST NOT 套该 1 小时规则。裁定换用新 `nextAt` 时 MUST 把被替换的旧猜记入该根漏记点，最多保留最近 3 个。关闭推演根 MUST NOT 仅因开关从展示快照去掉。写回成功后 MUST PUBLISH `app:predict:pro:notify`。写回 MUST 保留 Python 给出的叶子 `eventId`、`title`、显式 `rootEventId` 与该叶 expect。若上一份仍是根 `eventId` 旧形状，MUST 仍按根完成裁定，写回后 MUST 改成叶子身份。有子时 MUST NOT 因 `eventId` 不是根而跳过该条。

#### Scenario: 未满 1 小时留旧猜

- **WHEN** 某根旧 `nextAt` 已过点但尚未超过 1 小时，且该根尚未记下新发生
- **THEN** 写回后的展示与 pending MUST 仍为该旧 `nextAt`
- **AND** MUST 仍带该旧猜对应的叶子身份与 `rootEventId`
- **AND** MUST NOT 仅因 Python 已给出更晚时刻而提前换猜

#### Scenario: 超过 1 小时改用新猜

- **WHEN** 某根旧 `nextAt` 已超过 1 小时仍未记下，且 Python 给出未来正 `nextAt`
- **THEN** 写回 MUST 使用 Python 的新 `nextAt` 与新胜出叶子身份
- **AND** 展示 MUST 带上被替换的旧猜作为漏记点

#### Scenario: 真记下后立刻作废旧猜

- **WHEN** 该根在旧猜之后新增了一条真实发生并完成写回
- **THEN** MUST NOT 再因 1 小时宽限保留旧 `nextAt`
- **AND** 该根漏记点 MUST 清空

#### Scenario: 关闭根仍进入展示裁定

- **WHEN** 某根推演已关闭，且该根仍有未来正 `nextAt`
- **THEN** 写回后的展示 `events` MUST 仍可含该根对应叶子结果的正 `nextAt`
- **AND** MUST NOT 仅因该根关闭而跳过该根的 1 小时裁定

#### Scenario: 胜出子更换仍只留一根一条

- **WHEN** 上一份展示该根胜出叶子为母乳，本次 Python 改为配方奶，且旧猜已超过 1 小时
- **THEN** 写回后该根 MUST 仍只有一条
- **AND** 该条 `eventId` MUST 为配方奶
- **AND** MUST NOT 同时保留母乳与配方奶两条

### Requirement: Pro 出口 SHALL 覆盖推演开启且模型已给出正时刻的已发生桶

推理成功且模型已就绪时，对 ML 窗内已有真实发生的非预约根，若该根自身或某个已发生子能给出仍晚于当前时刻的正 `nextAt`，系统 MUST 在 Python 预测 JSON 中给出该根对应的一条胜出叶子结果，MUST 显式带 `rootEventId`，MUST NOT 因所属根卡推演关闭而省略。有子的根 MUST 只给出一条，对应最近要发生的胜出子。系统 MUST NOT 因样本少于亲和门槛而省略已算出的正 `nextAt`。模型给不出未来时刻时 MUST 省略该根，MUST NOT 用间隔中位数、亲和算法或默认间隔补时刻。窗内该根及其子均从未发生时 MUST NOT 编造 `nextAt`。

#### Scenario: 开启且已发生的桶进入 Pro 结果

- **WHEN** 某非预约根或其子在 ML 窗内已有真实发生，所属根卡推演开启，且模型给出未来正 `nextAt`
- **THEN** 推理成功后的 JSON `events` MUST 含该根对应叶子结果的正 `nextAt`
- **AND** MUST NOT 仅因发生次数少于基础轨亲和门槛而省略

#### Scenario: 非合并子桶分别覆盖

- **WHEN** 营养品根下 AD 与 3D 均在窗内发生过且模型均给出未来正 `nextAt`，AD 的 `nextAt` 更早，该根推演开启
- **THEN** JSON `events` MUST 只含该营养品根对应的一条
- **AND** 该条 `eventId` MUST 为 AD，`rootEventId` MUST 为该营养品根
- **AND** 该条 `nextAt` MUST 等于 AD 自己给出的预测时刻
- **AND** MUST NOT 同时列出 AD 与 3D 两条结果

#### Scenario: 模型给不出正间隔则省略不补

- **WHEN** 某已发生根及其子的时刻头均不可用或给不出晚于当前时刻的 `nextAt`
- **THEN** 系统 MUST 省略该根
- **AND** MUST NOT 用中位数、亲和或默认间隔写入该根 `nextAt`

#### Scenario: 关闭根仍进入 Python JSON

- **WHEN** 某非预约根或其子在 ML 窗内已有真实发生，所属根卡推演已关闭，且模型给出未来正 `nextAt`
- **THEN** 推理成功后的 JSON `events` MUST 仍含该根对应叶子结果的正 `nextAt` 与 `rootEventId`
- **AND** MUST NOT 仅因关闭集合读取失败而省略该根或让本次推理失败

### Requirement: 关闭推演的根 SHALL 从 Pro 待办展示与预警拿掉

系统 MUST 按宝宝读取已存的关闭推演根 `eventId` 集合。Go 成功写 Pro 推送待办时，MUST 按条目 `rootEventId` 从 pending 中去掉这些根对应的叶子结果。关闭的预约根 MUST NOT 再被合并进 Pro pending。展示快照 `events` 与 `alerts` MUST 保留这些根已算出的结果。学习与推理样本 MUST 仍包含这些根的非预约历史。关闭集合缺失、为空、无法解析或读取失败时 MUST 视为全部根推演开启。进行中 `activeEtas` MUST NOT 仅因关推演而删除。

#### Scenario: 关闭非合并根拿掉全部子桶

- **WHEN** 用户关闭营养品根推演且该根本可给出正 `nextAt`
- **THEN** 随后成功写入的 Pro pending MUST NOT 含 `rootEventId` 为该营养品根的条目
- **AND** 展示 `events` MUST 仍可含该根对应叶子结果的正 `nextAt`

#### Scenario: 关闭根仍参与学习

- **WHEN** 某根推演已关闭，随后该宝宝新增一条该根下的非预约记录并完成写回
- **THEN** 系统 MUST 仍用该条做重建学习
- **AND** 写回后的展示 MUST 仍可含该关闭根的裁定结果
- **AND** Pro pending MUST 仍不含该关闭根对应条目

#### Scenario: 重新打开后加回已算出的桶

- **WHEN** 用户重新打开某根推演，且展示快照已含该根对应叶子结果的未来正 `nextAt`
- **THEN** 随后成功写回 MUST 把该根正 `nextAt` 写回 Pro pending
- **AND** 展示 MUST NOT 要求先删再算才能再次给出该根

#### Scenario: 关闭集合读失败按全部开启

- **WHEN** Go 写回时关闭集合 Redis 读取失败，且 Python 已返回可用预测 JSON
- **THEN** 系统 MUST 视为全部根推演开启并继续写回
- **AND** MUST NOT 仅因该次读取失败把展示标为失败

### Requirement: 学习 SHALL 使用混合历史且出口仍按今日桶

学习 MUST 让模型接触混合事件及其用量、用时，MUST NOT 以亲和钟点权重、月龄半衰期、直方图护栏、漏记追赶、夜间窗打标或 `mergePredict` 作为 Pro 预测规则。推理出口 MUST 每个非预约根至多一条胜出叶子结果：无子的根用该根自己的正 `nextAt`；有子的根只用胜出子自己的正 `nextAt`，`eventId`/`title` MUST 为该子，并 MUST 显式带 `rootEventId`。有把握时该条 MUST 可带该胜出叶子的 expect。模型 MUST 能在学习中使用根下叶子的用量或用时。某根无法给出未来正 `nextAt` 时 MUST 省略该根，MUST NOT 伪造时刻。`nextAt` MUST 由时刻头直接给出的完整时刻还原为 unix 秒。系统 MUST NOT 再按间隔计算 `nextAt`。系统 MUST NOT 拆成小睡与夜睡两个出口。各用量、用时事件最近已完成量 MUST 作为额外特征，MUST NOT 替代混合历史。

#### Scenario: 合并根只出根时刻

- **WHEN** 喂养根下配方奶的未来 `nextAt` 早于母乳且推理成功
- **THEN** 该根对应条目 MUST 含正 `nextAt`
- **AND** 该 `nextAt` MUST 等于配方奶自己给出的预测时刻
- **AND** 该条 `eventId` 与 `title` MUST 为配方奶，并 MUST 带 `rootEventId` 指向喂养

#### Scenario: 合并学习仍可见叶子量

- **WHEN** 喂养根下存在配方奶用量与母乳时长记录并完成学习
- **THEN** 学习过程 MUST 能使用这些叶子量
- **AND** 出口 MUST 按该根一条叶子结果给出

#### Scenario: 非合并可带 expect

- **WHEN** 配方奶作为某根胜出子推理成功且用量有把握
- **THEN** 该叶子条目 MUST 含正 `nextAt`、`expectKind=amount` 与正 `expectAmount`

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
- **AND** 出口 MUST 只给该根一条叶子结果

### Requirement: 在线学习 SHALL 使用可逐条更新的稳定估计器

按宝宝学习 MUST 使用能根据混合历史自学昼夜与时量的树模型。首训与 CUD 重建 MUST 仍走该估计器。系统 MUST NOT 再要求逐条 `partial_fit`，MUST NOT 继续用无法自学昼夜的线性头给出 Pro 预测。该估计器 MUST 在现有混合特征上保持稳定：出现按小时计的间隔、已过时长或偶发跨很多天的间隔时，首训或重建后仍 MUST 学到与该宝宝历史同一量级的时刻、用时与用量。

#### Scenario: 首训后即可按新估计器推理

- **WHEN** 宝宝非预约不少于 30 条且完成首训
- **THEN** 随后推理 MUST 使用该树模型估计器
- **AND** MUST 仍每个已发生根至多返回一条正 `nextAt`

#### Scenario: 偶发长间隔后仍按稳定估计器出数

- **WHEN** 该宝宝混合窗含偶发跨很多天的间隔，且已完成当前版本首训或重建
- **THEN** 随后推理 MUST 仍使用该树模型估计器
- **AND** MUST 对仍能给出未来时刻的已发生根返回正 `nextAt`

### Requirement: nextAt SHALL 与该桶已观察间隔同一量级

首训或重建后，若该叶子历史相邻发生间隔明显长于 1 分钟，推理给出的 `nextAt` MUST 与该叶子已观察节律同一量级。有子根对应条目的 `nextAt` MUST 沿用其胜出叶子的该时刻。系统 MUST NOT 在多个根上一律给出当前时刻之后整 60 秒。系统 MUST NOT 因时刻头爆炸而对多个已发生根一律省略，也 MUST NOT 给出比 `lastStart` 多数个数量级的 `nextAt`。

#### Scenario: 常规喂养间隔不再是加一分钟

- **WHEN** 该宝宝睡眠或喂养间隔多为数小时，且在线模型已完成首训或重建并推理成功
- **THEN** 对应根的 `nextAt` MUST 明显晚于当前时刻之后 60 秒
- **AND** MUST NOT 对多个根一律给出当前时刻之后整一分钟

#### Scenario: 重建后喂养睡眠桶重新出现

- **WHEN** 该宝宝喂养或睡眠间隔多为数小时，当前版本模型已按秒级 ML 窗重建并推理成功
- **THEN** 对应已发生根 MUST 给出与该节律同一量级的 unix 秒 `nextAt`
- **AND** MUST NOT 只留下预约项而没有任何机器学习根

### Requirement: 非合并 expect SHALL 与已观察用时用量同一量级

用时、用量在有把握时 MUST 与该宝宝已观察用时、用量同一量级。胜出叶子条目若带 expect，MUST 使用该叶子自己的 expect。已观察睡眠用时多为数十分钟到数小时时，MUST NOT 给出个位数秒。已观察配方奶用量多为数十到数百时，MUST NOT 给出个位数用量。

#### Scenario: 睡眠用时不再是个位数秒

- **WHEN** 睡眠已有多条已结束记录，用时多为数十分钟到数小时，且推理成功并带 duration expect
- **THEN** `expectDurationSec` MUST 与这些已观察用时同一量级
- **AND** MUST NOT 给出个位数秒

#### Scenario: 配方奶用量不再是个位数

- **WHEN** 配方奶已有多条用量记录，用量多为数十到数百，且作为胜出子推理成功并带 amount expect
- **THEN** `expectAmount` MUST 与这些已观察用量同一量级
- **AND** MUST NOT 给出个位数用量

### Requirement: 推理响应 SHALL 含 expect 与进行中 ETA

推理成功时，胜出叶子有把握的对应条目 MUST 带与基础待办对齐的 expect 字段。对进行中用时，响应 MUST 含 `activeEtas` 项（`rootEventId`、`leafEventId`、`startAt`，有把握时正 `expectEndAt`）。单根输出 MUST 只取决于该宝宝在线模型与当前有效历史，MUST NOT 因单叶样本少而改走亲和回落。用时、用量 expect MUST 与该宝宝已观察用时、用量同一量级，MUST NOT 用个位数秒或个位数用量充数。进行中 `expectEndAt` MUST 按该用时 expect 计算。Pro MUST NOT 再因 `mergePredict` 而省略进行中的正 `expectEndAt`。

#### Scenario: 非合并推理带 expect

- **WHEN** 睡眠根推理成功且用时有把握
- **THEN** 该条 MUST 含 `eventId`、`rootEventId`、正 `nextAt`、`expectKind=duration` 与正 `expectDurationSec`
- **AND** 当已观察睡眠用时多为数十分钟到数小时时，`expectDurationSec` MUST NOT 为个位数秒

#### Scenario: 非合并进行中给出预计结束

- **WHEN** 睡眠正在计时且该叶用时预测可用
- **THEN** `activeEtas` MUST 含该进行中项及正 `expectEndAt`
- **AND** 当已观察睡眠用时多为数十分钟到数小时时，`expectEndAt` MUST NOT 只比 `startAt` 晚个位数秒

#### Scenario: 原先合并根进行中也可给预计结束

- **WHEN** 喂养根目录标记为合并预测，母乳正在计时且该叶用时预测可用
- **THEN** `activeEtas` MUST 含该进行中项及正 `expectEndAt`

### Requirement: 推理结果含结构化节律告警

写回后的 Pro 告警 MUST 能为每个有风险的非预约事件附带结构化告警列表。每条 MUST 含 `level`、`eventId`、`code`、`message`。告警 `eventId` MUST 为对应胜出叶子标识，告警文案 MUST 使用该叶子名。列表 MUST 可按重要性排序，供客户端展示最重要一条与全文。告警 `code` MUST 仅为节律偏离类，至少可出现 `long_gap` 与 `short_gap`。系统 MUST NOT 产出 `code=overdue`，MUST NOT 因当前时间已晚于 `nextAt` 而写入「已超过预计时刻」类预警。告警 MUST 按 Go 裁定后的展示 `nextAt` 计算。关闭推演根上的告警 MUST 仍可留在展示快照中。客户端过滤关闭根告警时 MUST 能按该叶子所属根判断。

#### Scenario: 多条告警可排序

- **WHEN** 写回判定同一宝宝有不少于两条节律告警
- **THEN** 响应 MUST 给出可比较 `level` 的结构化列表
- **AND** MUST NOT 只返回无法拆分的整段自然语言而不带 `eventId`/`code`

#### Scenario: 过期不再出 overdue 预警

- **WHEN** 某开启推演桶的裁定后 `nextAt` 已早于当前时间
- **THEN** Pro `alerts` MUST NOT 含该桶 `code=overdue`
- **AND** 若同时存在间隔明显偏离，MAY 仍给出 `long_gap` 或 `short_gap`

#### Scenario: 关闭根告警仍留在展示

- **WHEN** 某根推演已关闭，且该根按裁定后展示 `nextAt` 仍构成节律告警
- **THEN** 展示快照 `alerts` MUST 仍可含该根对应叶子告警
- **AND** MUST NOT 仅因关推演而在写键前丢掉该条

### Requirement: Predict next channel SHALL match by eventId and MAY reverse-match parentEventName

When `predict_channel=next`, the service MUST load imminent pending from Go and match the spoken event primarily by `eventId` (including catalog leaf/root resolution as today). When the spoken event is a leaf, the service MUST match the pending item whose `eventId` is that leaf; it MAY also match a legacy item whose `leafEventId` equals that leaf. When the spoken event is a root, the service MUST match the pending item whose `rootEventId` equals that root; it MAY also match a legacy item whose `eventId` equals that root. When no identity match exists, and the spoken/catalog root event has a non-empty authoritative `name`, the service MUST attempt to match pending items whose optional `parentEventName` equals that name after trim. The service MUST accept items that omit `parentEventName` (legacy). The service MUST ignore `expectLeafTitle`. 问子时若该根当前胜出叶子不是所指叶子，MUST NOT 播报该根另一叶子的结果。

#### Scenario: Child pending matched by eventId without leafTitle

- **WHEN** pending 项 `eventId` 指向配方奶、`rootEventId` 指向喂养、含 title、可选 parentEventName、无 expectLeafTitle，且用户所指事件 id 与该叶子 `eventId` 对齐
- **THEN** 服务 MUST 按该叶子 `eventId` 匹配并播报，MUST NOT 因缺 leafTitle 失败

#### Scenario: Root name reverse-matches child pending via parentEventName

- **WHEN** 用户话语解析到根事件（或根权威名），pending 中已有 `rootEventId` 为该根的叶子结果
- **THEN** 服务 MUST 命中该条并播报，MUST NOT 因 `eventId` 是叶子而判未命中

#### Scenario: Legacy root item without parentEventName

- **WHEN** pending 项无 parentEventName（旧客户端）
- **THEN** 服务 MUST 仍按 `eventId`、`rootEventId` 或兼容的 `leafEventId` 匹配

#### Scenario: Asking sibling leaf does not speak current winner

- **WHEN** 喂养根当前 pending 胜出叶子为配方奶，用户问母乳下次何时
- **THEN** 服务 MUST NOT 把配方奶条目当作母乳命中
- **AND** MUST NOT 因 `rootEventId` 同为喂养而误报
