# Proposal

## Why

Pro 展示里，历史 `lastStart` 与预约 `nextAt` 已是 unix 秒，机器学习桶的 `nextAt` 却出现 16–17 位数量级，和 `startTime` 不是同一格式。规格虽要求出口还原为 unix 秒，训推输入、模型间隔与 Go 写回都没有按秒级量级把关；一旦坏点写入，1 小时留旧规则还会把它一直留下。机器学习时间点必须回到与 `lastStart`、预约 `nextAt` 相同的 unix 秒。

## What Changes

- 机器学习使用的历史 `startTime`/`endTime`、deliver 新增载荷时刻，MUST 先归一成 unix 秒，再进入特征、标签与间隔。与 talk 查史相同：大于毫秒门槛的值按毫秒折秒。归一后仍不是 unix 秒量级的行 MUST NOT 进入学习标签。
- 推理出口 `nextAt`、`lastStart`、`expectEndAt`、`startAt` MUST 为与历史 `startTime` 相同格式的 unix 秒。`medianSec` 与 `expectDurationSec` MUST 为秒级时长。系统 MUST NOT 把毫秒、微秒或模型爆炸后的天文数字当作这些字段返回。
- 给不出 unix 秒量级未来 `nextAt` 的桶 MUST 省略，MUST NOT 改用中位数、亲和或默认间隔补时刻。
- 盘上模型若 `lastStartTime` 或已存间隔不是秒级量级，MUST 视为不可用；满 30 条后的下一次 train/infer/deliver MUST 按当前 ML 窗重建后再给出预测。
- **BREAKING（写回裁定）**：Go MUST NOT 把非 unix 秒量级的 `nextAt` 写入 Pro pending、展示或叫醒。上一份展示里这种坏点 MUST 立即作废，MUST NOT 套 1 小时留旧。Python 给出合法 unix 秒未来时刻则用新；否则省略该桶。
- 本变更不要求卡面把时刻显示到秒，也不改内部按小时缩放的学习尺度。出口单位回到 unix 秒即可。
- 兄弟仓 `go_ai_talk` 同步写回校验与坏点作废。Flutter 仍消费既有字段，数值恢复为 unix 秒后无需改字段。

本仓假设：今日 unix 秒为 10 位、与 `time.Now().Unix()` / 历史 `startTime` 同量级；`>= 1e12` 的时刻值不是 unix 秒。间隔秒级量级指与该宝宝真实发生间隔同一数量级，而不是 10^15 以上的间隔。

## Capabilities

### New Capabilities

（无。）

### Modified Capabilities

- `prediction`：训推时刻归一为 unix 秒；出口时间点与 `lastStart`/预约 `nextAt` 同格式；秒级量级异常的模型重建；禁止把非秒级 `nextAt` 当作有效预测。
- `protocol-contracts`：infer/deliver 的 `nextAt` 必须是与 `startTime` 同量级的 unix 秒；Go 写回拒绝并立即作废非 unix 秒量级的旧猜。

## Impact

- 本仓 `prediction/samples.py`、`prediction/trainer.py`、`prediction/service.py`：时刻归一、出口量级校验、坏模型重建。
- 兄弟仓 `go_ai_talk`：`predict_pro_writeback` 在裁定前校验 `nextAt` 为 unix 秒；非秒级旧猜不进入 1 小时留旧。
- Redis 展示/pending：写回后的机器学习 `nextAt` 恢复为与预约项相同的 10 位 unix 秒。
- 发布顺序：先 prediction 归一与重建，再 Go 写回拒收坏点；随后对有效 Pro 宝宝做一次 ensure 或快照刷新，确认展示 `nextAt` 已回到 unix 秒。
