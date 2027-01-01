# Spec Delta

## ADDED Requirements

### Requirement: 进行中根 SHALL 省略下次预计时刻

infer 与 deliver 成功时，非预约根下若存在进行中用时记录，系统 MUST 省略该根下全部叶子的下次 `nextAt`。进行中 MUST 指用量为 0 且结束时刻未设。省略 MUST 覆盖正在计时的叶子，也 MUST 覆盖同根其它叶子。系统 MUST NOT 再为这些叶子出口下次 `nextAt` 或对应原因。其它没有进行中用时的非预约根 MUST 仍可按既有规则出口下次 `nextAt`。

#### Scenario: 睡眠计时中不再给出下次睡眠时刻

- **WHEN** 睡眠正在计时，且 infer 或 deliver 成功
- **THEN** 成功响应 MUST NOT 含睡眠根或其叶子的下次 `nextAt`
- **AND** MUST NOT 再为这些叶子出口下次原因

#### Scenario: 小睡计时中夜睡也不给下次时刻

- **WHEN** 睡眠根下小睡正在计时，夜睡当前未在计时，且推理成功
- **THEN** 成功响应 MUST NOT 含小睡的下次 `nextAt`
- **AND** MUST NOT 含夜睡的下次 `nextAt`

#### Scenario: 其它根仍可给出下次时刻

- **WHEN** 睡眠正在计时，喂养根没有进行中用时，且喂养叶仍能给出下次时刻
- **THEN** 成功响应 MUST 仍可含喂养叶的下次 `nextAt`
- **AND** MUST NOT 仅因睡眠正在计时而省略喂养叶

### Requirement: 进行中省略 SHALL 保留预计结束且停止后恢复

进行中 `activeEtas` MUST NOT 因对应根省略下次 `nextAt` 而被删除。有把握时 MUST 仍可给出正 `expectEndAt`。该根全部进行中用时停止并再次推理成功后，系统 MUST 按既有规则恢复该根叶子的下次 `nextAt`。预约约定时刻 MUST NOT 套这道省略。过点满 2 小时改猜与超过 12 小时省略 MUST NOT 让进行中根重新出口下次 `nextAt`。

#### Scenario: 进行中仍给预计结束

- **WHEN** 睡眠正在计时且该叶用时预测可用
- **THEN** `activeEtas` MUST 含该进行中项
- **AND** 用时有把握时 MUST 含正 `expectEndAt`
- **AND** MUST NOT 因省略下次 `nextAt` 而删除该 ETA

#### Scenario: 停止计时后恢复下次时刻

- **WHEN** 睡眠计时已停止，该叶再次推理成功且仍能给出下次时刻
- **THEN** 成功响应 MUST 重新含该叶下次 `nextAt`
- **AND** MUST NOT 仅因刚才进行过而继续省略

#### Scenario: 预约不套进行中省略

- **WHEN** 某预约根仍有约定 `nextAt`，且另有非预约用时正在计时
- **THEN** 系统 MUST NOT 仅因这道非预约进行中省略而去掉该预约时刻

### Requirement: 问下一次时进行中根 SHALL 按进行中回答

用户询问某非预约根或其叶子下一次何时，且该根正在进行用时计时，系统 MUST 按进行中回答。有正预计结束时 MUST 说该结束时刻或剩余时间。没有正预计结束时 MUST 只表达正在进行，MUST NOT 编造结束钟点。系统 MUST NOT 再用近 7 日间隔算法或其它冷路径编造该根下一次开始时刻。

#### Scenario: 睡眠计时中问下次何时改说预计结束

- **WHEN** 睡眠正在计时，用户问下次睡眠什么时候，且进行中预计结束可用
- **THEN** 回答 MUST 使用该预计结束时刻或剩余时间
- **AND** MUST NOT 说出下一次睡眠开始时刻

#### Scenario: 没有预计结束时只说正在进行

- **WHEN** 睡眠正在计时，用户问下次睡眠什么时候，且没有正预计结束
- **THEN** 回答 MUST 表达睡眠正在进行
- **AND** MUST NOT 编造结束钟点或下一次开始时刻

### Requirement: 基础轨进行中根 SHALL 不给出下次时刻

基础轨本地预测在某非预约根存在进行中用时记录时，MUST NOT 给出该根下次 `nextAt`。同根其它叶子 MUST 同样不给出。选用 Pro 且快照已不含该根下次 `nextAt` 时，卡面、首页最近下一步、接下来三小时与小组件 MUST NOT 再读到该根下次时刻。计时卡 MUST 仍可展示已计时长与预计结束。

#### Scenario: 基础轨睡眠计时中没有下次时刻

- **WHEN** 当前选用基础轨，睡眠正在计时
- **THEN** 基础轨 MUST NOT 给出睡眠根下次 `nextAt`
- **AND** 首页最近下一步 MUST NOT 把睡眠当作下一次要发生的事件

#### Scenario: Pro 快照省略后首页不再读到下次时刻

- **WHEN** 当前选用 Pro，睡眠正在计时，且写回后的快照已不含睡眠下次 `nextAt`
- **THEN** 首页最近下一步与接下来三小时 MUST NOT 再读到睡眠下次时刻
- **AND** 睡眠计时卡 MUST 仍可展示已计时长
