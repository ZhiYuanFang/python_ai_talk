# Spec Delta

## ADDED Requirements

### Requirement: 推理与写回 SHALL 不再读取关闭推演集合

infer 与 deliver 成功时，系统 MUST 对 ML 窗内已发生且能给出合法 `nextAt` 的非预约叶出点，MUST NOT 因本机或历史关闭推演集合省略该叶。Go 写回展示与 pending 时 MUST NOT 再读取关闭推演根集合，MUST NOT 仅因该集合丢掉 Python 已给出的叶。学习与推理样本 MUST 仍包含这些叶的非预约历史。进行中 `activeEtas` MUST NOT 因本机开关删除。

#### Scenario: 关闭根仍进入 Python JSON

- **WHEN** 某非预约叶在 ML 窗内已有真实发生，用户已在本机关闭其根推演，且模型仍给出合法 `nextAt`
- **THEN** 推理成功后的 JSON `events` MUST 仍含该叶
- **AND** MUST NOT 仅因本机开关省略该叶

#### Scenario: 写回 pending 不再按关闭集合过滤

- **WHEN** Python 给出某叶合法 `nextAt`，且该叶所属根曾被写入关闭推演集合，随后 Pro 写回成功
- **THEN** 展示 `events` 与 pending MUST 仍可含该叶
- **AND** MUST NOT 仅因旧关闭集合从 pending 拿掉该叶

#### Scenario: 关闭叶仍参与学习

- **WHEN** 用户已在本机关闭某根推演，随后该宝宝新增一条该根下的非预约记录并完成写回
- **THEN** 系统 MUST 仍用该条做学习
- **AND** 写回后的展示与 pending MUST 仍可含该叶已算出的结果

### Requirement: 关推演 SHALL 不再触发 Pro 写回

用户在本机关闭或打开推演时，Go MUST NOT 因此向 prediction 取数或写回 Pro 键。关推演后服务端叫醒 MUST NOT 要求立刻停止。本机开关 MUST 仍只影响客户端展示过滤。停记叶的服务端省略 MUST 仍按既有过点窗口，在后续 CUD、ensure、切轨或其它既有写回时生效。

#### Scenario: 拨开关不写回

- **WHEN** 已登录用户在预测页关闭某根推演
- **THEN** Go MUST NOT 因这次开关变更写回 Pro pending 或展示
- **AND** MUST NOT 要求客户端上报关闭根集合

#### Scenario: 关推演后叫醒不必立刻停

- **WHEN** 用户关闭某根推演，且该根下叶仍有机器学习给出的合法 `nextAt`
- **THEN** 在下一次既有写回之前，Pro pending MUST 仍可含该叶
- **AND** MUST NOT 仅因关推演立刻清空该叶叫醒

## REMOVED Requirements

### Requirement: 关闭推演的根 SHALL 从 Pro 待办展示与预警拿掉

**Reason**: 关推演只保留本机展示过滤。停记叶改由过点窗口在推理与写回时省略，服务端不再按关闭集合过滤 pending。
**Migration**: 写回按 Python 本次叶子结果写 pending；旧 `voice:predict:forecastoff:{deviceNo}` 不再读取。本机开关继续藏卡面、tip 与小组件。
