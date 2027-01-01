# Proposal

## Why

现网按叶上次开始给出 `nextAt` 后，过点仍会继续返回该叶。用户已经不再记录的事件，预计时刻会停在过去很久，卡面仍挂着过期预计。只按日历「今天」过滤又盖不住 0 点前后的昨日过点。需要只藏过期预计：过点超过当前前后 12 小时所覆盖的窗口就不再返回，未来点继续给出。

## What Changes

- 非预约机器学习叶若 `nextAt` 早于推理当下超过 12 小时，infer 与 deliver MUST 省略该叶。系统 MUST NOT 因该叶 `lastStart` 已经很久，但 `nextAt` 仍在未来，而省略该叶。
- 「今日」MUST 按当前时刻前后 12 小时理解，MUST NOT 按上海日历日 0 点切开。过点未满 12 小时的 `nextAt` MUST 仍可出口。未来 `nextAt` MUST 仍可出口，MUST NOT 再加 12 小时上限。
- 查询锚 MUST 仍为该叶上次开始。过点未满 12 小时时 MUST 继续拿着原猜点，MUST NOT 因过点改猜更晚时刻。
- **BREAKING（出口）**：过点超过 12 小时的叶不再出现在 Python 预测 JSON、写回后的展示与 pending。
- Go 写回时，Python 省略的叶 MUST 从展示与 pending 拿掉。预约与进行中 ETA MUST NOT 套这道闸。
- 不因 `lastStart` 过旧而隐藏仍给出未来点的叶。不改估计器、`MODEL_VERSION`、影响名单、本来预计与综合因素。不编写测试文件。不部署，除非用户明确要求。

## Capabilities

### New Capabilities

（无。过期预计省略仍归入既有 `prediction` / `protocol-contracts`。）

### Modified Capabilities

- `prediction`：过点超过 12 小时的非预约叶不再返回；过点未满 12 小时与未来点仍返回。
- `protocol-contracts`：infer/deliver 与 Go 写回按同一过期窗口省略叶子。

## Impact

- `prediction/trainer.py`、`prediction/service.py`：推理出口按 `now - 12h` 过滤过期 `nextAt`。
- 兄弟仓 `go_ai_talk`：写回继续「Python 省略则省略」；需确认过期叶不会被旧展示留下。
- Hub 与 Flutter 无新字段；过期叶从快照消失后卡面不再展示。
- 主规格尚未合并按叶出口与过点持有；本 delta 按现网叶子出口来写。前序未归档 change 不在本变更归档。
- 需发版：`python-prediction`、Go voice。不升模型版本。
