# Tasks

## 1. Python 按该叶上次开始训练与推理

- [x] 1.1 `fit_online_model` 只在该叶自己被记下时收集时刻样本，查询锚为该条开始时刻。用一次含中间其它叶记录的重建核对：该叶时刻样本查询锚都等于该叶自己的开始，不再含其它叶发生时刻
- [x] 1.2 `_predict_leaf_item` 与 `infer_online` 改用该叶 `lastStart` 做查询锚，`nextAt = lastStart + remaining`，只省略不晚于该叶 `lastStart` 的点。用同一宝宝历史不变、只把墙钟从晚上拨到更晚的两次推理核对：睡眠 `nextAt` 保持不变
- [x] 1.3 过点后 Python 成功 JSON 仍返回该叶上次开始算出的 `nextAt`。用猜点已早于当前墙钟、该叶尚未再记下的一次 infer 核对：该叶仍在 `events` 里，且没有改成更晚点
- [x] 1.4 `_attach_expect` 的用量与用时都改用该叶本次 `nextAt` 取特征；进行中 ETA 仍用当前时刻。用一次配方奶推理和一次进行中睡眠核对：下一次用量/用时查询锚等于该叶 `nextAt`，`activeEtas` 查询锚仍是当前时刻
- [x] 1.5 `MODEL_VERSION` 升到 12；version 11 触发重建，只读 status 的 `trained` 为假且不改写该文件。用盘上 version 11 文件走 infer 核对会重建，status 能识别为旧模型

## 2. Go 去掉 1 小时留旧与漏记点

- [x] 2.1 `adjudicatePredictProItem` 删除 1 小时留旧，写回采用本次 Python 给出的该叶 `nextAt` 与 expect，即使该点已过墙钟。用过点睡眠写回核对：展示与 pending 仍为该过点，没有改成更晚猜点
- [x] 2.2 写回不再生成、追加或保留 `missedTips`，并清掉上一份展示残留。用旧展示带漏记点的一次写回核对：新展示该叶不再含这些漏记点
- [x] 2.3 `lastStart` 变大或变小都立刻换用本次结果；Python 省略该叶则省略。用一次新增该叶记录、一次删除最近一次记录核对都会换猜，且都不写漏记点
- [x] 2.4 预约与 `activeEtas.expectEndAt` 仍不套机器学习时刻滚动。用一次含预约和进行中睡眠的写回核对：预约时刻与 ETA 结束时刻未被机器学习过点规则改写

## 3. 联调核对

- [ ] 3.1 同一宝宝历史不变，仅等待墙钟从晚上走到更晚后再推理：睡眠 `nextAt` 与用时保持为按上次开始算出的值，不得滑到次日更晚钟点
- [ ] 3.2 该叶猜点过墙钟后仍未补记：展示继续拿着原 `nextAt`，卡面可显示超时，不得省略该叶，也不得出现「可能漏记」
- [ ] 3.3 该叶补记一条新发生后：展示改用新的上次开始重算，不得继续拿着记下前的旧猜点
- [x] 3.4 列出需发版进程：`python-prediction` 与 Go voice。核对已升 `MODEL_VERSION` 到 12，部署后须重建 version 11。Flutter 无新字段

## Workflow follow-up

- 用户要求归档时再归档本变更，也再处理仍未归档的前序 prediction change。
- 归档时合并本 delta；若实现阶段已写妥主规格，可 `--skip-specs` 后删除本 change 目录。默认不保留 `openspec/changes/archive/`。
- 本仓 apply 先完成 Python；Go 任务需在兄弟仓 `go_ai_talk` 落地后再做联调。
- 不编写测试文件；验收按 spec Scenario 与手工核对。
- 不部署，除非用户明确要求。
