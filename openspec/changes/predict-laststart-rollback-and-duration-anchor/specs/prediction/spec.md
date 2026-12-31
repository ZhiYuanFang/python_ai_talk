# Spec Delta

## ADDED Requirements

### Requirement: lastStart 回退 SHALL 立刻作废旧猜

某叶本次推理给出的正 `lastStart` 若小于展示中该叶旧 `lastStart`，Go 写回 MUST 立即作废旧猜，并 MUST 改用本次未来 `nextAt` 与 expect。系统 MUST NOT 仅因旧 `nextAt` 仍在未来，或 `now - 旧 nextAt <= 3600`，继续保留旧时刻、旧用时或旧 `lastStart`。该次回退作废 MUST NOT 把旧猜写入漏记点。`lastStart` 未变时，普通 CUD 仍按 1 小时留旧。

#### Scenario: 删除最近睡眠后换回当前猜

- **WHEN** 展示里睡眠 `lastStart` 为刚补记的晚间开始时刻，`nextAt` 为次日凌晨，用户删除该条后本次推理给出更早的 `lastStart` 与仍在未来的新 `nextAt`
- **THEN** 写回后的展示与 pending MUST 使用本次新 `nextAt` 与 expect
- **AND** MUST NOT 继续留下次日凌晨旧猜或已删记录的 `lastStart`
- **AND** MUST NOT 把被作废的旧猜写入该叶漏记点

#### Scenario: 改早最近开始时刻后换猜

- **WHEN** 用户把该叶最近一次发生的开始时刻改早，随后写回时本次 `lastStart` 小于旧 `lastStart`，且旧 `nextAt` 仍在未来
- **THEN** 写回 MUST 使用本次未来 `nextAt` 与 expect
- **AND** MUST NOT 再因未满 1 小时留下旧猜

#### Scenario: lastStart 未变的其它叶仍留旧

- **WHEN** 普通 CUD 写回时某叶 `lastStart` 与上次展示相同，旧 `nextAt` 尚未超过 1 小时，且本次不是刷新重训或重训完成二次写回
- **THEN** 该叶 MUST 仍留旧 `nextAt`
- **AND** MUST NOT 仅因 Python 已给出另一未来时刻而提前换猜

### Requirement: 下一次用时 SHALL 按预测开始时刻取特征

用时头训练 MUST 仍以该条开始时刻为查询锚。给出下一次 `expectDurationSec` 时，系统 MUST 用该叶本次已预测的 `nextAt` 作为查询锚构造特征。系统 MUST NOT 再用当前墙钟时刻估下一次用时。时刻头推理 MUST 仍使用当前时刻。用量 expect 与进行中 ETA MUST 仍使用当前时刻。已观察夜里长睡多为十余小时、白天小睡约一小时时，若下一次睡眠 `nextAt` 落在该宝宝惯常夜睡开始时段，`expectDurationSec` MUST 与夜里长睡同一量级。

#### Scenario: 下午查询夜睡用时不再落到小睡

- **WHEN** 当前为下午，该宝宝夜里长睡多为十余小时、白天小睡约一小时，睡眠推理给出晚上的未来 `nextAt` 且用时有把握
- **THEN** 该条 `expectDurationSec` MUST 与夜里长睡同一量级
- **AND** MUST NOT 仅因本次查询发生在下午而给出白天小睡量级用时

#### Scenario: 下一次用时查询锚是预测开始时刻

- **WHEN** 某用时叶推理成功并给出未来正 `nextAt` 与 duration expect
- **THEN** 该次用时特征 MUST 使用该 `nextAt` 作为查询锚
- **AND** MUST NOT 使用当前墙钟时刻作为该次下一次用时的查询锚

#### Scenario: 进行中 ETA 仍按当前时刻

- **WHEN** 睡眠正在计时且该叶用时预测可用
- **THEN** `activeEtas.expectEndAt` MUST 仍按当前时刻估计尚未结束的用时
- **AND** MUST NOT 把进行中 ETA 改成按下一次预测 `nextAt` 取特征

## MODIFIED Requirements

### Requirement: Go SHALL 按 1 小时裁定 nextAt 并写回 Pro 键

Go MUST 作为 Pro pending、alerts、activeEtas 与展示快照的唯一写者。写回前 MUST 读取上一份展示，并按叶裁定 `nextAt`：旧猜仍未超过 1 小时则留旧；`now - 旧 nextAt > 3600` 且 Python 给出未来时刻则用新；超过 1 小时且 Python 未给出该叶则省略。无旧猜而 Python 给出未来时刻 MUST 直接用新。该叶自上次写回后已有新的真实发生时，MUST 立即作废旧猜。该叶本次 `lastStart` 小于旧 `lastStart` 时，MUST 立即作废旧猜并改用本次未来时刻与 expect，MUST NOT 把旧猜写入漏记点。预约 MUST NOT 套该滚动。`activeEtas.expectEndAt` MUST NOT 套该 1 小时规则。因超时换用新 `nextAt` 时 MUST 把被替换的旧猜记入该叶漏记点，最多保留最近 3 个。关闭推演根 MUST NOT 仅因开关从展示快照去掉。写回成功后 MUST PUBLISH `app:predict:pro:notify`。写回时 MUST 保留 Python 给出的叶子 `eventId`、`rootEventId` 与 expect。手动刷新重训后的写回，以及 24 小时异步重训完成后的二次写回，MUST 允许突破 1 小时留旧。CUD 当次写回在未伴随上述重训完成、且该叶 `lastStart` 既未变大也未变小时，MUST 仍套 1 小时留旧。

#### Scenario: 未满 1 小时留旧猜

- **WHEN** 某叶旧 `nextAt` 已过点但尚未超过 1 小时，且该叶尚未记下新发生，`lastStart` 也未回退，且本次写回不是刷新重训或重训完成二次写回
- **THEN** 写回后的展示与 pending MUST 仍为该旧 `nextAt`
- **AND** MUST NOT 仅因 Python 已给出更晚时刻而提前换猜

#### Scenario: 超过 1 小时改用新猜

- **WHEN** 某叶旧 `nextAt` 已超过 1 小时仍未记下，且 Python 给出未来正 `nextAt`
- **THEN** 写回 MUST 使用 Python 的新 `nextAt`
- **AND** 展示 MUST 带上被替换的旧猜作为漏记点

#### Scenario: 真记下后立刻作废旧猜

- **WHEN** 该叶在旧猜之后新增了一条真实发生并完成写回
- **THEN** MUST NOT 再因 1 小时宽限保留旧 `nextAt`
- **AND** 该叶漏记点 MUST 清空

#### Scenario: lastStart 回退后立刻作废旧猜

- **WHEN** 该叶本次 `lastStart` 小于上次展示中的 `lastStart`，且旧 `nextAt` 仍未超过 1 小时或仍在未来
- **THEN** MUST NOT 再因 1 小时宽限保留旧 `nextAt` 与旧 expect
- **AND** MUST NOT 把该旧猜写入漏记点

#### Scenario: 关闭根仍进入展示裁定

- **WHEN** 某根推演已关闭，且该根下叶子仍有未来正 `nextAt`
- **THEN** 写回后的展示 `events` MUST 仍可含该叶正 `nextAt`
- **AND** MUST NOT 仅因该根关闭而跳过该叶的 1 小时裁定

### Requirement: 推理响应 SHALL 含 expect 与进行中 ETA

推理成功时，胜出叶子有把握的根条目 MUST 带与基础待办对齐的 expect 字段。对进行中用时，响应 MUST 含 `activeEtas` 项（`rootEventId`、`leafEventId`、`startAt`，有把握时正 `expectEndAt`）。单根输出 MUST 只取决于该宝宝在线模型与当前有效历史，MUST NOT 因单叶样本少而改走亲和回落。用时、用量 expect MUST 与该宝宝已观察用时、用量同一量级，MUST NOT 用个位数秒或个位数用量充数。下一次用时 MUST 按该叶预测 `nextAt` 估计。进行中 `expectEndAt` MUST 按该用时 expect 计算。Pro MUST NOT 再因 `mergePredict` 而省略进行中的正 `expectEndAt`。

#### Scenario: 非合并推理带 expect

- **WHEN** 睡眠根推理成功且用时有把握
- **THEN** 该条 MUST 含 `eventId`、正 `nextAt`、`expectKind=duration` 与正 `expectDurationSec`
- **AND** 当已观察睡眠用时多为数十分钟到数小时时，`expectDurationSec` MUST NOT 为个位数秒
- **AND** 该 `expectDurationSec` MUST 按本次预测 `nextAt` 的开始时段估计

#### Scenario: 非合并进行中给出预计结束

- **WHEN** 睡眠正在计时且该叶用时预测可用
- **THEN** `activeEtas` MUST 含该进行中项及正 `expectEndAt`
- **AND** 当已观察睡眠用时多为数十分钟到数小时时，`expectEndAt` MUST NOT 只比 `startAt` 晚个位数秒

#### Scenario: 原先合并根进行中也可给预计结束

- **WHEN** 喂养根目录标记为合并预测，母乳正在计时且该叶用时预测可用
- **THEN** `activeEtas` MUST 含该进行中项及正 `expectEndAt`
