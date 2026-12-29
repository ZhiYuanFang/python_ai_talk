# Proposal

## Why

关推演现在会在 Go 写回时把学习结果从 Pro 展示、预警和 pending 里一起删掉。用户重新打开开关时，前端必须等下一次写回才能再看到数字。开关只该影响推送和卡面显隐，不该打断机器学习，也不该因为关闭集合暂时读不到就把整次写回卡住。

## What Changes

- Python 学习、推理与 JSON 出口 MUST 继续覆盖关闭根。关闭集合 MUST NOT 改变样本、模型或 `nextAt`/`duration`/`amount`。关闭集合缺失、为空、无法解析或 Redis 读取失败时，推理 MUST 仍成功返回。
- Go 写回的展示快照、展示 `events`/`alerts` 与 SSE MUST 保留关闭根已算出的数字，以便前端重新打开开关后立刻显示。App 仍按本机开关置灰关闭卡。
- Go MUST 只在推送相关出口过滤关闭根：Pro pending、延时叫醒、fire 匹配、切轨补发、Live Activity 临近候选。非合并根 MUST 同时去掉全部子桶。关闭的预约根 MUST NOT 进入 Pro pending。进行中 `activeEtas` MUST NOT 仅因关推演而删除。
- **BREAKING（内部写回语义）**：关闭集合 Redis 读取失败时，Go MUST 视为全部根推演开启并继续裁定与写回，MUST NOT 把展示标失败，也 MUST NOT 让 CUD 后的 pending 因此一直空着。键缺失、空串、无法解析仍视为全部开启。上报写入失败仍拒绝该次 HTTP。
- Hub 写回失败原因不再把「关闭推演集合读不到」当作写回失败。未归档的 `hub-predict-pro-fail-reason` 若随后归档，MUST NOT 把该失败码重新写成写回失败。
- 兄弟仓 `go_ai_talk` / `flutter_ai_talk` 同步写回、锁屏候选与卡面即时恢复。

本仓假设：关/开推演仍上报集合并触发 `mutation=none` 写回，以便立刻按新开关重写 pending；展示结果继续保留关闭根。

## Capabilities

### New Capabilities

（无。）

### Modified Capabilities

- `prediction`：Python 出口不再按推演开关裁剪；关闭根仍学习并给出时刻；Go 展示保留结果，仅推送过滤；关闭集合读失败默认全开。
- `protocol-contracts`：关推演写回后展示快照可仍含关闭根；写回 MUST NOT 因关闭集合读失败而失败。

## Impact

- 本仓 `prediction/`：推理与 deliver JSON 继续含关闭根；旧的关闭集合只读过滤若仍存在，MUST NOT 再让推理或 deliver 失败。
- 兄弟仓 `go_ai_talk`：写回展示保留全量结果；pending/LA/叫醒按关闭集合过滤；读失败记日志并按全开继续。
- 兄弟仓 `flutter_ai_talk`：Pro 快照可含关闭根；本机开关置灰；重新打开后用已有快照立刻显示，不必等快照删根。
- 发布顺序：先 Go 写回与 LA 过滤，再 Flutter 即时恢复，Python 规格同步去掉出口裁剪。
