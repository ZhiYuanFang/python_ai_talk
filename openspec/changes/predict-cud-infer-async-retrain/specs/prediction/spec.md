# Spec Delta

## ADDED Requirements

### Requirement: 特征维数变化时 SHALL 同步重建后再推理

盘上当前版本模型若特征长度与当前目录或 ML 窗不符，MUST 视为不可推理。该宝宝非预约不少于 30 条时，下一次 train、infer 或 deliver MUST 按当时最近最多 1000 条非预约同步重建后再给出预测。重建完成前 MUST NOT 用旧权重输出 `nextAt` 或 expect。只读 status MUST NOT 把这种模型报成已完成。

#### Scenario: CUD 遇维数不符当次重建

- **WHEN** 已有当前版本模型，但特征长度与当前目录或窗不符，随后发生非预约新增、修改或删除且满 30 条
- **THEN** 系统 MUST 当次按近窗重建后再推理
- **AND** MUST NOT 仍用维数不符的旧模型返回本次 `nextAt`

#### Scenario: 刷新遇维数不符当次重建

- **WHEN** 已选用 Pro 的快照刷新取数时，盘上模型特征长度与当前目录或窗不符且满 30 条
- **THEN** 系统 MUST 当次重建后再推理写回
- **AND** MUST NOT 跳过重建只拿旧模型推理

### Requirement: 满 24 小时的 CUD SHALL 异步重训并二次写回

已有当前版本模型且特征维数一致时，非预约 CUD 在当次用当前模型推理返回之后，若距上次成功训练已满 24 小时，系统 MUST 按当时最近最多 1000 条非预约异步重训。未满 24 小时 MUST NOT 仅因该次 CUD 启动重训。重训成功后 MUST 再推理并二次写回 Pro 结果。无 CUD 且无手动刷新时，MUST NOT 仅因墙钟满 24 小时主动重训。同一宝宝同时只允许一次重训。

#### Scenario: 满 24 小时的新增先出数再后台重训

- **WHEN** 已有当前版本模型且维数一致，距上次成功训练已满 24 小时，随后成功新增一条非预约
- **THEN** 本次返回的预测 MUST 来自重训前的当前模型与更新后的特征
- **AND** MUST 启动异步重训
- **AND** 重训成功后 MUST 二次写回

#### Scenario: 未满 24 小时的 CUD 不重训

- **WHEN** 已有当前版本模型且维数一致，距上次成功训练未满 24 小时，随后成功修改一条非预约
- **THEN** 本次 MUST 用当前模型配新特征返回预测
- **AND** MUST NOT 启动重训

#### Scenario: 无人操作不因满 24 小时重训

- **WHEN** 距上次成功训练已满 24 小时，且没有 CUD、手动刷新、关推演、ensure 或切轨
- **THEN** 系统 MUST NOT 仅因墙钟满 24 小时重训或改写 Pro 键

## MODIFIED Requirements

### Requirement: 新增记录 SHALL 逐条在线学习

已有当前版本模型且特征维数一致时，每新增一条非预约记录，系统 MUST 用当时 ML 窗最近最多 1000 条混合非预约重算特征，并用当前模型立刻推理返回本次 Pro 预测。MUST NOT 再对该条做逐条增量更新，MUST NOT 再在该次新增请求内整模重建，MUST NOT 再等待新增满 30 条。推理 MUST 看见当时窗内已含该条的混合非预约历史。预约新增 MUST NOT 触发时刻模型学习。无当前版本模型或维数不符时，仍 MUST 先按既有门槛同步首训或重建。

#### Scenario: 新增一条立即学习并预测

- **WHEN** 已有当前版本模型、维数一致，且成功新建一条非预约记录
- **THEN** 系统 MUST 用当时窗内近 1000 条重算特征
- **AND** MUST 用当前模型返回本次 `nextAt` 结果
- **AND** MUST NOT 等待该次请求内整模重建完成才返回

#### Scenario: 新增超过 100 条仍继续学习

- **WHEN** 首训后累计新增使见过的非预约记录超过 1000 条
- **THEN** 随后新增 MUST 仍按当时窗内最近最多 1000 条非预约取特征并推理
- **AND** MUST NOT 仅因超过 1000 条而停止使用当前模型

### Requirement: 新增学习后 MUST NOT 再启动后台满额重训

已有当前版本模型且特征维数一致时，每新增、修改或删除非预约记录，系统 MUST 在当次请求内用当前模型配新特征完成推理。未满 24 小时 MUST NOT 启动后台整模重训。满 24 小时的 CUD MAY 在当次推理返回后另启一次异步重训，MUST NOT 因距上次训练累计新增达到 30 条或其他固定新增次数重训。首训门槛「非预约合计不少于 30 条」MUST 仍只用于首次产出模型。

#### Scenario: 新增一条不启动后台重训

- **WHEN** 已有当前版本模型且维数一致，距上次成功训练未满 24 小时，成功新建一条非预约并完成本次推理
- **THEN** 本次返回的预测 MUST 来自当前在线模型与更新后的特征
- **AND** MUST NOT 再启动后台重训

#### Scenario: 累计新增满 30 条仍只增量学习

- **WHEN** 已有当前版本模型且维数一致，距上次成功训练未满 24 小时，且距上次首训或重训后又新增满 30 条非预约
- **THEN** 随后这次新增 MUST 仍用当前模型配新特征立即推理
- **AND** MUST NOT 仅因累计新增满 30 条另启后台整模重训

#### Scenario: 改删仍当次重建

- **WHEN** 用户修改或删除已学习的非预约记录，且当前模型可用、维数一致、距上次成功训练未满 24 小时
- **THEN** 系统 MUST 用当时近 1000 条重算特征并用当前模型推理
- **AND** MUST NOT 在该次请求内整模重建

### Requirement: 改删 SHALL 取近 100 条重建

用户手动修改或删除历史，以及补记导致既有窗口语义变化时，若已有当前版本模型且特征维数一致，系统 MUST 从 ML Redis 窗读取去掉预约后按发生时刻最近最多 1000 条非预约，重算特征并用当前模型推理。当次返回 MUST 使用该次当前模型结果。系统 MUST NOT 为该次取特征翻页拉取 history `v2/list`。新增非预约 MUST 走与改删相同的当次取窗推理。维数不符、无当前版本模型或旧版本时，MUST 仍当次近窗重建后再推理。

#### Scenario: 修改用量后重建

- **WHEN** 用户把一条已学习的配方奶用量从 120 改为 80，且当前模型可用、维数一致
- **THEN** 系统 MUST 按窗内近 1000 条重算特征
- **AND** MUST 用当前模型返回预测
- **AND** 当次特征 MUST 使用改后的用量

#### Scenario: 删除记录后重建

- **WHEN** 用户删除一条已进入模型的非预约记录，且当前模型可用、维数一致
- **THEN** 系统 MUST 按窗内近 1000 条重算特征
- **AND** MUST NOT 继续把已删记录当作当次推理特征中的有效事实

#### Scenario: 新增后也按近窗重建

- **WHEN** 用户新增一条非预约配方奶，且当前模型可用、维数一致
- **THEN** 系统 MUST 按窗内近 1000 条重算特征并用当前模型推理
- **AND** MUST NOT 只对这一条做增量更新后返回预测

### Requirement: Go SHALL 按 1 小时裁定 nextAt 并写回 Pro 键

Go MUST 作为 Pro pending、alerts、activeEtas 与展示快照的唯一写者。写回前 MUST 读取上一份展示，并按叶裁定 `nextAt`：旧猜仍未超过 1 小时则留旧；`now - 旧 nextAt > 3600` 且 Python 给出未来时刻则用新；超过 1 小时且 Python 未给出该叶则省略。无旧猜而 Python 给出未来时刻 MUST 直接用新。该叶自上次写回后已有新的真实发生时，MUST 立即作废旧猜。预约 MUST NOT 套该滚动。`activeEtas.expectEndAt` MUST NOT 套该 1 小时规则。裁定换用新 `nextAt` 时 MUST 把被替换的旧猜记入该叶漏记点，最多保留最近 3 个。关闭推演根 MUST NOT 仅因开关从展示快照去掉。写回成功后 MUST PUBLISH `app:predict:pro:notify`。写回时 MUST 保留 Python 给出的叶子 `eventId`、`rootEventId` 与 expect。手动刷新重训后的写回，以及 24 小时异步重训完成后的二次写回，MUST 允许突破 1 小时留旧，按本次 Python 给出的未来时刻与 expect 更换展示。CUD 当次写回在未伴随上述重训完成时，MUST 仍套 1 小时留旧。

#### Scenario: 未满 1 小时留旧猜

- **WHEN** 某叶旧 `nextAt` 已过点但尚未超过 1 小时，且该叶尚未记下新发生，且本次写回不是刷新重训或重训完成二次写回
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

#### Scenario: 关闭根仍进入展示裁定

- **WHEN** 某根推演已关闭，且该根下叶子仍有未来正 `nextAt`
- **THEN** 写回后的展示 `events` MUST 仍可含该叶正 `nextAt`
- **AND** MUST NOT 仅因该根关闭而跳过该叶的 1 小时裁定

#### Scenario: 二次写回突破 1 小时留旧

- **WHEN** 满 24 小时的 CUD 已完成第一次写回，随后异步重训成功并二次写回，某叶旧 `nextAt` 仍未超过 1 小时且该叶没有更新的真实发生
- **THEN** 写回 MUST 使用本次新模型给出的未来 `nextAt` 与 expect
- **AND** MUST NOT 继续留下重训前的旧猜

#### Scenario: 刷新重训写回突破 1 小时留旧

- **WHEN** 已选用 Pro 的手动刷新已完成重训与推理，某叶旧 `nextAt` 仍未超过 1 小时且该叶没有新的真实发生
- **THEN** 写回 MUST 使用本次新模型给出的未来 `nextAt` 与 expect
- **AND** MUST NOT 仅因未满 1 小时留下刷新前的旧猜

### Requirement: 刷新 Pro 快照 SHALL 先回旧展示再异步写回

`GET` Pro 快照时，Go MUST 先返回当前 Redis 展示。随后 MUST 异步要求 Python 按当时近窗重训，再用新模型取当前预测；该次写回 MUST 允许突破 1 小时留旧，再经 SSE 通知前端。没人打开 App 且无 CUD、关推演、ensure 或切轨时，系统 MUST NOT 仅因满 1 小时主动重算。

#### Scenario: 刷新先看到旧缓存

- **WHEN** 已选用 Pro 的客户端请求快照且 Redis 仍有上一份展示
- **THEN** 该次 GET MUST 先返回这份旧展示
- **AND** MUST NOT 等待本次 Python 重训或推理完成才返回

#### Scenario: 无人刷新不因满小时重算

- **WHEN** 某叶旧 `nextAt` 已超过 1 小时，且没有快照刷新、CUD、关推演、ensure 或切轨
- **THEN** 系统 MUST NOT 仅因墙钟满 1 小时改写 Pro 键

#### Scenario: 手动刷新每次重训

- **WHEN** 已选用 Pro 的客户端请求快照，且该宝宝非预约不少于 30 条、当前版本模型可用
- **THEN** 随后异步取数 MUST 先按当时近窗重训
- **AND** MUST 用重训后的模型推理并写回
- **AND** MUST NOT 只拿刷新前模型做只读推理

### Requirement: Python 推理 SHALL 只返回当前之后的预测 JSON

`python-prediction` 的 infer 与 deliver 在成功时 MUST 返回根级预测 JSON，MUST 只包含仍晚于当前时刻、且为 unix 秒量级的正 `nextAt`。给不出未来时刻，或给不出 unix 秒量级时刻的根 MUST 省略。系统 MUST NOT 因该次 infer 或 deliver 写入 Pro pending、alerts、activeEtas 或展示快照，MUST NOT 由 Python PUBLISH `app:predict:pro:notify`。语音只读 infer MUST 使用当前模型推理，MUST NOT 仅因该次问答重训。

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
- **AND** MUST NOT 仅因该次问答重训

#### Scenario: 关推演后的只读推理不重建

- **WHEN** Go 因用户关闭某根推演通知 deliver 且 `mutation=none`
- **THEN** 系统 MUST 用当前模型推理并返回 JSON
- **AND** MUST NOT 仅因这次开关变更重建在线模型

#### Scenario: 非 unix 秒量级的 nextAt 省略

- **WHEN** 某叶子时刻头给出的正值不是与当前时刻同一量级的 unix 秒
- **THEN** 成功响应 MUST 省略依赖该叶子的根条目
- **AND** MUST NOT 用中位数、亲和或默认间隔补一个 `nextAt`

### Requirement: 关闭推演的根 SHALL 从 Pro 待办展示与预警拿掉

系统 MUST 按宝宝读取已存的关闭推演根 `eventId` 集合。Go 成功写 Pro 推送待办时，MUST 从 pending 中去掉这些根。关闭的预约根 MUST NOT 再被合并进 Pro pending。展示快照 `events` 与 `alerts` MUST 保留这些根已算出的结果。学习与推理样本 MUST 仍包含这些根的非预约历史。关闭集合缺失、为空、无法解析或读取失败时 MUST 视为全部根推演开启。进行中 `activeEtas` MUST NOT 仅因关推演而删除。

#### Scenario: 关闭非合并根拿掉全部子桶

- **WHEN** 用户关闭营养品根推演且该根本可给出正 `nextAt`
- **THEN** 随后成功写入的 Pro pending MUST NOT 含该营养品根
- **AND** 展示 `events` MUST 仍可含该根的正 `nextAt`

#### Scenario: 关闭根仍参与学习

- **WHEN** 某根推演已关闭，随后该宝宝新增一条该根下的非预约记录并完成写回
- **THEN** 系统 MUST 仍用该条进入当次特征；若触发 24 小时重训或手动刷新重训，MUST 仍用该条做重训学习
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

### Requirement: 在线学习 SHALL 使用可逐条更新的稳定估计器

按宝宝学习 MUST 使用能根据混合历史自学昼夜与时量的树模型。首训、维数或版本触发的同步重建、满 24 小时异步重训与手动刷新重训 MUST 仍走该估计器。系统 MUST NOT 再要求逐条 `partial_fit`，MUST NOT 继续用无法自学昼夜的线性头给出 Pro 预测。该估计器 MUST 在现有混合特征上保持稳定：出现按小时计的间隔、已过时长或偶发跨很多天的间隔时，首训或重训后仍 MUST 学到与该宝宝历史同一量级的时刻、用时与用量。

#### Scenario: 首训后即可按新估计器推理

- **WHEN** 宝宝非预约不少于 30 条且完成首训
- **THEN** 随后推理 MUST 使用该树模型估计器
- **AND** MUST 仍按根返回正 `nextAt`

#### Scenario: 偶发长间隔后仍按稳定估计器出数

- **WHEN** 该宝宝混合窗含偶发跨很多天的间隔，且已完成当前版本首训或重训
- **THEN** 随后推理 MUST 仍使用该树模型估计器
- **AND** MUST 对仍能给出未来时刻的已发生根返回正 `nextAt`
