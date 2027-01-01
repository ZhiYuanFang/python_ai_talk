# Spec Delta

## ADDED Requirements

### Requirement: prediction 进行中根省略下次时刻内部契约

infer 与 deliver 成功时，非预约根下若存在用量为 0 且结束时刻未设的进行中用时记录，成功响应 MUST NOT 再含该根下任何叶子的下次 `nextAt`。`activeEtas` MUST 仍可含该进行中项。其它没有进行中用时的非预约根 MUST 仍可解析出下次 `nextAt`。该根计时停止后的成功响应 MUST 能重新解析出该根叶子的下次 `nextAt`。Python MUST NOT 因省略这些叶子而写 Pro Redis。

#### Scenario: 成功响应不含进行中根的下次时刻

- **WHEN** infer 或 deliver 成功，且睡眠正在计时
- **THEN** 成功响应 MUST NOT 再解析出睡眠根或其叶子的下次 `nextAt`
- **AND** MUST 仍能解析出该进行中项的 `activeEtas`

#### Scenario: 同根其它叶子也不出现在成功响应

- **WHEN** infer 或 deliver 成功，睡眠根下小睡正在计时，夜睡未在计时
- **THEN** 成功响应 MUST NOT 再解析出小睡或夜睡的下次 `nextAt`

#### Scenario: 停止计时后成功响应重新带上下次时刻

- **WHEN** 睡眠计时已停止，随后 infer 或 deliver 成功，且该叶仍能给出下次时刻
- **THEN** 成功响应 MUST 能重新解析出该叶 unix 秒 `nextAt`

### Requirement: Go 写回 SHALL 拿掉进行中根的下次时刻并保留 ETA

Go 写回 Pro 展示与 pending 时，Python 因进行中省略的非预约叶 MUST 从展示 `events` 与 pending 拿掉。系统 MUST NOT 因上一份展示仍有该叶而留下下次 `nextAt`。`activeEtas` MUST 仍按 Python 本次结果写回。其它未省略的叶子 MUST 仍采用 Python 本次 `nextAt`。预约 MUST NOT 套这道省略。写回成功后 Hub 总览 MUST NOT 再读出该进行中根的下次 `nextAt`，MUST 仍能读到进行中 ETA。

#### Scenario: 写回后展示与 pending 不再含进行中睡眠

- **WHEN** Python 因睡眠正在计时省略睡眠叶下次 `nextAt`，随后 Pro 写回成功
- **THEN** 展示 `events` 与 pending MUST NOT 再含睡眠下次 `nextAt`
- **AND** Hub 总览 MUST NOT 再读出该下次时刻
- **AND** 展示 `activeEtas` MUST 仍可含该进行中项

#### Scenario: 写回不得用旧展示留下进行中根的下次时刻

- **WHEN** 上一份展示仍含睡眠下次 `nextAt`，本次 Python 因睡眠正在计时省略该叶，随后写回成功
- **THEN** 新展示与 pending MUST NOT 继续留下该旧 `nextAt`

#### Scenario: 其它根写回仍保留下次时刻

- **WHEN** 睡眠正在计时，Python 仍给出喂养叶下次 `nextAt`，随后写回成功
- **THEN** 展示与 pending MUST 仍含该喂养叶 `nextAt`
- **AND** MUST NOT 仅因睡眠正在计时而拿掉喂养叶
