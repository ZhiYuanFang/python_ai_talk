# Tasks

## 1. Python 出口不受推演开关裁剪

- [x] 1.1 确认 infer/deliver 在根卡关闭时仍返回该根已发生桶的正 `nextAt`、用量与用时；用一次关闭根后的推理 JSON 核对关闭根仍在 `events` 中
- [x] 1.2 确认关闭集合缺失、坏 JSON 或读取失败都不会让 infer/deliver 失败；若 `prediction/forecast_off.py` 仍可能被调用，读取失败 MUST 降级为全开而不是抛错中断推理。用代码路径核对 deliver/infer 主路径不因关闭集合失败返回错误
- [x] 1.3 同步本仓主规格 `prediction` 与 `protocol-contracts` 中本变更对应条文，确认不再要求写回时从展示 `events`/`alerts` 去掉关闭根，并写明关闭集合读失败默认全开

## 2. Go 展示保留与推送过滤

- [x] 2.1 在 `go_ai_talk` 写回中对关闭根继续做 1 小时裁定，并把结果写入展示 `events`/`alerts`；确认关闭营养品根后展示仍可含 AD/3D，pending 不含这些子桶
- [x] 2.2 关闭集合 Redis 读取失败时记警告并按全开继续写回，展示不得因此标失败；确认 CUD 后即使该读取失败，只要 Python JSON 可用，pending 仍能被写回
- [x] 2.3 Pro Live Activity 临近候选改为只读已过滤 pending，pending 为空时不得回落展示 `events`；确认关闭根即使留在展示且已进窗，也不会进入 Pro 临近候选
- [x] 2.4 去掉把 `forecast_off_unreadable` 当作写回失败的路径；若归档 `hub-predict-pro-fail-reason`，确认主规格不再把关闭集合读不到列为写回失败。同步本仓 prediction 主规格与 runbook 中「写回前读取关闭集合」的说明
- [x] 2.5 在 `flutter_ai_talk` 让 Pro 快照可含关闭根，卡面与预警仍按本机开关隐藏；重新打开且当前快照已有正 `nextAt` 时立刻显示。手工关根再打开，确认不必等快照删根或再次写回才看到数字
- [x] 2.6 核对 Flutter 接下来 3 小时与首页 tip 仍不选用关闭根；`dart analyze` 确认触及的 Dart 文件无新增 error。本变更不把 apply 阶段 release 打包列为阻塞项

## Workflow follow-up

- 用户要求归档时再分别归档三仓 `predict-forecast-retain-results`。
- 归档 `hub-predict-pro-fail-reason` 时核对失败码列表，避免把关闭集合读失败写回失败语义带回主规格。
