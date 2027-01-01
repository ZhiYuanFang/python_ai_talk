# Proposal

## Why

现网按叶上次开始给出 `nextAt` 后，过点未满 12 小时仍拿着原猜点。用户超过 2 小时仍未补记时，卡面继续挂着这个已放弃的点，而不是后面那一次。过点超过 12 小时的叶仍应省略，避免停记事件被一路往后猜回来。

## What Changes

- 生成预测的当下，非预约机器学习叶若按上次开始算出的 `nextAt` 已早于推理时刻满 2 小时（含），且尚未过点超过 12 小时，系统 MUST 视为用户不再补记该点，MUST 改猜该点之后的下一次时刻。
- 改猜后的新 `nextAt` 若仍超时满 2 小时，MUST 继续往后猜，直到新点超时不足 2 小时，或落到未来。系统 MUST NOT 把已放弃的过点继续当作本次出口。
- 过点不足 2 小时时，MUST 仍返回按上次开始算出的原猜点，MUST NOT 改猜更晚时刻。
- 按上次开始算出的原猜点若已早于推理当下超过 12 小时，该叶 MUST 继续省略，MUST NOT 因改猜更晚时刻而重新出口。
- 出口 `lastStart` MUST 仍为该叶真实上次开始。虚拟跳过点 MUST NOT 写入真实历史。
- 原因中的当前预计、本来预计与综合因素 MUST 对齐改猜后的出口时刻。
- **BREAKING（出口）**：过点满 2 小时且未超过 12 小时的叶，不再返回原过点 `nextAt`，改为返回后面那一次。
- Go 写回 MUST 采用 Python 本次给出的改猜时刻；Python 因超过 12 小时省略的叶 MUST 仍从展示与 pending 拿掉。
- 预约与进行中 ETA MUST NOT 套这道改猜。不改估计器、`MODEL_VERSION`、影响名单训练口径、进度告警。不编写测试文件。不部署，除非用户明确要求。

## Capabilities

### New Capabilities

（无。过点满 2 小时改猜下一次仍归入既有 `prediction` / `protocol-contracts`。）

### Modified Capabilities

- `prediction`：过点满 2 小时且未超过 12 小时时改猜下一次；过点不足 2 小时仍拿原猜点；超过 12 小时仍省略。
- `protocol-contracts`：infer/deliver 与 Go 写回按同一过点窗口采用改猜后的 `nextAt`，超过 12 小时仍省略该叶。

## Impact

- `prediction/trainer.py`、`prediction/reason.py`、`prediction/service.py`：推理出口按 2 小时改猜、12 小时省略；原因对齐改猜后的时刻。
- 兄弟仓 `go_ai_talk`：写回采用 Python 本次 `nextAt`；超过 12 小时省略的叶不得被旧展示留下。
- Hub 与 Flutter 无新字段；写回后卡面展示改猜后的时刻。过点不足 2 小时仍可显示已超时。
- 主规格尚未合并按叶出口、过点持有与 12 小时省略；本 delta 按现网叶子出口来写。前序未归档 change 不在本变更归档。
- 需发版：`python-prediction`、Go voice。不升模型版本。
