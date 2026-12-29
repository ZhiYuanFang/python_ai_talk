# Proposal

## Why

选用 Pro 后，预测页上推演仍开启、且该桶已有真实发生的事件，只要模型给出正 `nextAt`，结果就应进入 Pro 待办与展示；用户在预测页关掉某根卡推演后，该根及其子桶还须从 Pro 待办、临近提醒和预警里一起拿掉。当前推理会写出已能算出的桶，但关推演只存在 Flutter 本机，Pro 写键看不见关闭集合。同时 Pro 预警里的 `overdue` 与卡片「已超时」重复，且依赖推理当时的 `now`，确定整段去掉。

## What Changes

- Pro 出口覆盖：对预测页推演仍开启、ML 窗内该今日桶已有真实发生、且模型给出正间隔的事件，deliver 写入的 Pro `events` MUST 含该桶正 `nextAt`。非合并根按子桶计。模型给不出正间隔时 MUST 省略该桶，MUST NOT 用中位数、亲和或默认间隔补时刻。从未发生的根继续不出间隔预测。
- 关推演除外：Flutter 将预测页关闭的根 `eventId` 上报到 Go，按宝宝持久化。关/开开关 MUST 立刻触发 Pro 重写，MUST NOT 等到下一次喂养记录。关闭根 MUST 从 Pro pending、展示 `events`、预警中去掉；非合并根 MUST 连同其子桶一起去掉。预约根关闭后 MUST NOT 再合并进 Pro pending。
- 学习仍使用全量非预约历史，关闭推演 MUST NOT 把该根记录从训练样本中剔除。重新打开后，下一次 deliver MUST 能把模型已给出正 `nextAt` 的桶加回。
- Pro 结构化预警 MUST NOT 再产出 `code=overdue`。保留 `long_gap` 与 `short_gap`。过了预计时刻的事件由预测卡自己展示超时，不再进入预警列表。
- **BREAKING（内部契约）**：deliver 写 Pro 键前 MUST 读取该宝宝已存关闭根集合；关推演上报成为新的 App API。兄弟仓 `go_ai_talk` / `flutter_ai_talk` 需同步契约与实现。

本仓假设：关闭集合按 `deviceNo` 而不是按 `wxId` 存储，与现有本机开关、基础 pending 最后写入覆盖同一模型；「真实发生」以当前 ML 窗内该桶记录为准；进行中计时的 `activeEtas` 不因关推演删除。

## Capabilities

### New Capabilities

（无。）

### Modified Capabilities

- `prediction`：Pro 出口覆盖已算出的开启桶；关推演过滤写键；预警去掉 `overdue`。
- `protocol-contracts`：关闭根上报与 deliver 过滤契约；`alerts` 不再含 `overdue`。

## Impact

- 本仓 `prediction/`：`alerts.py` 去掉 overdue；deliver 按关闭根过滤 events/alerts/pending。
- 兄弟仓 `go_ai_talk`：按宝宝保存关闭根集合；新增已登录上报 API；关开关后异步通知 deliver（`mutation=none`）；CUD 后的 deliver 仍读已存集合。
- 兄弟仓 `flutter_ai_talk`：关/开推演后上报关闭根，并触发服务端 Pro 重写；本地卡面过滤保持。
- Redis：新增按宝宝关闭根集合键。叫醒消费仍按 pending 匹配，拿掉后的旧延时消息按现有 stale 跳过。
- 不改估计器、今日桶合并规则、亲和禁令、ML 窗取史。
