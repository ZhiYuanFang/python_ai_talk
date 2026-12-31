# Tasks

## 1. Python 下一次用时改按预测开始时刻

- [x] 1.1 `_attach_expect` 对 duration 改用该叶本次 `nextAt` 构造特征，时刻头仍用当前时刻。用一次下午推理核对：睡眠给出晚上 `nextAt` 时，用时特征查询锚等于该 `nextAt`，不等于当前墙钟
- [x] 1.2 用量 expect 仍用当前时刻；`predict_leaf_duration` 的进行中 ETA 仍用当前时刻。用一次配方奶推理和一次进行中睡眠核对：用量查询锚与 `activeEtas` 用时查询锚都还是当前时刻
- [x] 1.3 不升 `MODEL_VERSION`，不改训练样本查询锚。用盘上当前 version 11 模型做一次 infer，核对不会因本变更触发重建，且夜里长睡为主的宝宝在下午问到晚上睡眠时，`expectDurationSec` 回到夜睡量级而不是白天小睡量级

## 2. Go 在 lastStart 回退时立刻换猜

- [x] 2.1 `adjudicatePredictProItem` 在本次 `lastStart` 小于旧展示 `lastStart` 时强制采用本次 `nextAt` 与 expect，且不把旧猜写入 `missedTips`。用旧猜仍在未来、删除最近一次睡眠后的写回核对：展示换成新时刻和新用时，漏记点不含被作废的旧猜
- [x] 2.2 把该叶最近一次开始时刻改早后，同样按 `lastStart` 回退换猜。用一次改早写回核对：不再因旧 `nextAt` 仍在未来而留旧
- [x] 2.3 `lastStart` 变大仍立刻作废旧猜；`lastStart` 未变的普通 CUD 仍套 1 小时留旧。用一次新增该叶记录核对会换猜，用一次未改该叶最近发生的其它叶 CUD 核对仍留旧
- [x] 2.4 回退时若 Python 未给出该叶未来时刻，省略该叶，不得留旧。用回退后模型省略该叶的写回核对展示不再保留旧 `nextAt`

## 3. 联调核对

- [ ] 3.1 补记一条晚间睡眠后再删掉：删除写回后展示睡眠 `nextAt` 与 `lastStart` 须回到当前窗口推理结果，不得继续停在补记期间的次日凌晨猜，也不得继续钉住已删记录的 `lastStart`
- [ ] 3.2 同一宝宝下午查看下一次夜睡：展示用时须与该宝宝夜里长睡同一量级，不得再给出白天小睡量级
- [x] 3.3 列出需发版进程：`python-prediction` 与 Go voice。核对未升 `MODEL_VERSION`，Flutter 无需因本变更发版

## Workflow follow-up

- 用户要求归档时再归档本变更，也再处理仍未归档的前序 prediction change。
- 归档时合并本 delta；若实现阶段已写妥主规格，可 `--skip-specs` 后删除本 change 目录。默认不保留 `openspec/changes/archive/`。
- 本仓 apply 先完成 Python；Go 任务需在兄弟仓 `go_ai_talk` 落地后再做联调。
- 不编写测试文件；验收按 spec Scenario 与手工核对。
- 不部署，除非用户明确要求。
