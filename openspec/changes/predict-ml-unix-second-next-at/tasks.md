# Tasks

## 1. python-prediction 时刻归一与出口 unix 秒

- [x] 1.1 在读取 ML 窗与 deliver 新增载荷时，把 `startTime`/`endTime` 归一为 unix 秒：`> 1e12` 按毫秒折秒，归一后须与当前时刻同量级。用一条秒级样本和一条毫秒样本手工核对：特征与间隔都按秒计算，无法归一的行不进时刻标签
- [x] 1.2 推理出口校验 `nextAt`、`lastStart`、`startAt`、正 `expectEndAt` 为与当前时刻同量级的 unix 秒，`medianSec` 与正 `expectDurationSec` 为秒级时长。用一次成功 infer 核对：合法桶的 `nextAt` 与 `lastStart` 同为 10 位 unix 秒；非秒级 `nextAt` 的桶被省略且没有中位数补点
- [x] 1.3 盘上模型若 `lastStartTime` 或已存间隔不是秒级量级，视为不可推理；满 30 条后的 train/infer/deliver 按当前 ML 窗重建。只读 status 对这种文件 `trained=false` 且不写盘。手工准备一份间隔为天文数字的模型后走 infer，确认先重建再给出 unix 秒 `nextAt`
- [x] 1.4 将本 change 的 prediction / protocol-contracts delta 合并进本仓主规格，确认主规格写明出口与 `lastStart`/预约 `nextAt` 同为 unix 秒，且非秒级旧猜不得套 1 小时留旧

## 2. Go 写回拒收非 unix 秒 nextAt

- [x] 2.1 在 `go_ai_talk` 写回裁定前校验 `nextAt` 与 `time.Now().Unix()` 同量级；Python 给出的非秒级 `nextAt` 视为该桶未给出。用固定原料 JSON 手工走写回，确认 pending/展示/叫醒不含 16 位 `nextAt`
- [x] 2.2 上一份展示里非 unix 秒量级的旧 `nextAt` 立即作废，不套 1 小时留旧，也不写入 `missedTips`；Python 若给出合法 unix 秒未来时刻则改用新值。用一份含 16 位旧 `nextAt` 的展示手工写回，确认坏点被换掉或省略
- [x] 2.3 同步兄弟仓 prediction 规格中的写回校验与坏点作废条文，确认 Go 不再把非 unix 秒 `nextAt` 写入 Pro 键

## 3. 对照规格手工收口

- [x] 3.1 按本 change 的 prediction / protocol-contracts Scenario 手工核对：毫秒折秒、无法归一不进标签、出口与 `lastStart` 同量级、非秒级省略、坏模型重建、status 不报完成、Go 拒收并立即作废非秒级旧猜
- [ ] 3.2 对有效 Pro 宝宝做一次 ensure 或快照刷新，确认展示里机器学习 `nextAt` 与预约项、`lastStart` 同为 unix 秒，不再出现 16–17 位时刻

## Workflow follow-up

- 用户要求归档时再合并 delta 并删除本 change 目录。
- 兄弟仓规格在实现阶段同步；本仓归档不代替 `go_ai_talk` 的规格收口。
