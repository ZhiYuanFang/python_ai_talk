# Spec Delta

## ADDED Requirements

### Requirement: prediction 推理原因内部契约

infer 与 deliver 成功时，每条带正 `nextAt` 的非预约叶 MUST 含原因对象。每条带正 `expectEndAt` 的进行中 ETA MUST 含原因对象。原因 MUST 含往常规律、影响事件数组与本次结论。影响事件 MUST 最多 3 条，每条 MUST 含被抽掉记录的身份与相对本次完整推理的差值。缺原因 MUST NOT 单独让整次推理失败，但成功给出的上述条目 MUST 带原因。Python MUST NOT 因返回原因而写 Pro Redis。

#### Scenario: 成功叶子可解析原因

- **WHEN** infer 或 deliver 成功且某非预约叶带正 `nextAt`
- **THEN** 该条 MUST 能解析出往常规律、不超过 3 条的影响事件与本次结论
- **AND** 影响事件 MUST 含差值

#### Scenario: 成功 ETA 可解析原因

- **WHEN** infer 或 deliver 成功且某进行中项带正 `expectEndAt`
- **THEN** 该 ETA MUST 能解析出往常已观察用时、不超过 3 条的影响事件与本次 `expectEndAt`

### Requirement: Go 展示与 Hub 总览原因契约

Go 写回 Pro 展示时，MUST 把 Python 给出的叶子原因写入展示 `events`，把 ETA 原因写入展示 `activeEtas`。Hub 设备预测总览 MUST 返回这些展示原因。pending 叫醒项 MUST NOT 要求携带原因。关闭推演 MUST NOT 仅因开关从展示原因里删掉该叶。旧客户端忽略新字段时，原有 `nextAt` 与 expect 读取 MUST 仍可用。

#### Scenario: 写回后展示含原因

- **WHEN** Python 某叶给出正 `nextAt` 与原因，随后 Pro 写回成功
- **THEN** 展示该叶 MUST 仍含该原因
- **AND** pending MUST NOT 要求携带该原因

#### Scenario: Hub 总览读到展示原因

- **WHEN** Hub 按 `deviceNo` 读取预测总览且展示快照已含原因
- **THEN** 总览 Pro 事件与进行中 ETA MUST 能读到对应原因
- **AND** MUST NOT 为该次只读总览重新推理
