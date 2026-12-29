# Spec Delta

## MODIFIED Requirements

### Requirement: Go SHALL 按 1 小时裁定 nextAt 并写回 Pro 键

Go MUST 作为 Pro pending、alerts、activeEtas 与展示快照的唯一写者。写回前 MUST 读取上一份展示，并按桶裁定 `nextAt`：旧猜仍未超过 1 小时则留旧；`now - 旧 nextAt > 3600` 且 Python 给出未来时刻则用新；超过 1 小时且 Python 未给出该桶则省略。无旧猜而 Python 给出未来时刻 MUST 直接用新。该桶自上次写回后已有新的真实发生时，MUST 立即作废旧猜。预约 MUST NOT 套该滚动。`activeEtas.expectEndAt` MUST NOT 套该 1 小时规则。裁定换用新 `nextAt` 时 MUST 把被替换的旧猜记入该桶漏记点，最多保留最近 3 个。关闭推演根 MUST NOT 仅因开关从展示快照去掉。写回成功后 MUST PUBLISH `app:predict:pro:notify`。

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

#### Scenario: 关闭根仍进入展示裁定

- **WHEN** 某根推演已关闭，且该根下已发生桶仍有未来正 `nextAt`
- **THEN** 写回后的展示 `events` MUST 仍可含该桶正 `nextAt`
- **AND** MUST NOT 仅因该根关闭而跳过该桶的 1 小时裁定

### Requirement: Pro 出口 SHALL 覆盖推演开启且模型已给出正时刻的已发生桶

推理成功且模型已就绪时，对 ML 窗内已有真实发生的非预约桶，若模型给出仍晚于当前时刻的正 `nextAt`，系统 MUST 在 Python 预测 JSON 中给出该桶，MUST NOT 因所属根卡推演关闭而省略。非合并根 MUST 按子桶分别给出。系统 MUST NOT 因该桶样本少于亲和门槛而省略已算出的正 `nextAt`。模型给不出未来时刻时 MUST 省略该桶，MUST NOT 用该桶间隔中位数、亲和算法或默认间隔补时刻。窗内从未发生的桶 MUST NOT 编造 `nextAt`。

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

#### Scenario: 关闭根仍进入 Python JSON

- **WHEN** 某非预约桶在 ML 窗内已有真实发生，所属根卡推演已关闭，且模型给出未来正 `nextAt`
- **THEN** 推理成功后的 JSON `events` MUST 仍含该桶正 `nextAt`
- **AND** MUST NOT 仅因关闭集合读取失败而省略该桶或让本次推理失败

### Requirement: 关闭推演的根 SHALL 从 Pro 待办展示与预警拿掉

系统 MUST 按宝宝读取已存的关闭推演根 `eventId` 集合。Go 成功写 Pro 推送待办时，MUST 从 pending 中去掉这些根；非合并根 MUST 同时去掉其全部子桶。关闭的预约根 MUST NOT 再被合并进 Pro pending。展示快照 `events` 与 `alerts` MUST 保留这些根已算出的结果。学习与推理样本 MUST 仍包含这些根的非预约历史。关闭集合缺失、为空、无法解析或读取失败时 MUST 视为全部根推演开启。进行中 `activeEtas` MUST NOT 仅因关推演而删除。

#### Scenario: 关闭非合并根拿掉全部子桶

- **WHEN** 用户关闭营养品根推演且该根下 AD、3D 本可给出正 `nextAt`
- **THEN** 随后成功写入的 Pro pending MUST NOT 含 AD 或 3D
- **AND** 展示 `events` MUST 仍可含这些子桶的正 `nextAt`

#### Scenario: 关闭根仍参与学习

- **WHEN** 某根推演已关闭，随后该宝宝新增一条该根下的非预约记录并完成写回
- **THEN** 系统 MUST 仍用该条做在线学习
- **AND** 写回后的展示 MUST 仍可含该关闭根的裁定结果
- **AND** Pro pending MUST 仍不含该关闭根

#### Scenario: 重新打开后加回已算出的桶

- **WHEN** 用户重新打开某根推演，且展示快照已含该根下已发生桶的未来正 `nextAt`
- **THEN** 随后成功写回 MUST 把该桶正 `nextAt` 写回 Pro pending
- **AND** 展示 MUST NOT 要求先删再算才能再次给出该桶

#### Scenario: 关闭集合读失败按全部开启

- **WHEN** Go 写回时关闭集合 Redis 读取失败，且 Python 已返回可用预测 JSON
- **THEN** 系统 MUST 视为全部根推演开启并继续写回
- **AND** MUST NOT 仅因该次读取失败把展示标为失败

### Requirement: 推理结果含结构化节律告警

写回后的 Pro 告警 MUST 能为每个有风险的非预约事件附带结构化告警列表。每条 MUST 含 `level`、`eventId`、`code`、`message`。列表 MUST 可按重要性排序，供客户端展示最重要一条与全文。告警 `code` MUST 仅为节律偏离类，至少可出现 `long_gap` 与 `short_gap`。系统 MUST NOT 产出 `code=overdue`，MUST NOT 因当前时间已晚于 `nextAt` 而写入「已超过预计时刻」类预警。告警 MUST 按 Go 裁定后的展示 `nextAt` 计算。关闭推演根上的告警 MUST 仍可留在展示快照中。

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
- **THEN** 展示快照 `alerts` MUST 仍可含该根告警
- **AND** MUST NOT 仅因关推演而在写键前丢掉该条
