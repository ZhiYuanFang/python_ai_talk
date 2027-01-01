# Proposal

## Why

用时事件正在进行时，系统已经在估这次何时结束，却仍按这次开始去猜下一次开始。卡面虽改画计时，首页提示、待办和问答仍可能读到这个下一次时刻。用户已确认：进行中的事件不给下一次时刻；同根其它叶子也不给。

## What Changes

- 非预约根下只要存在进行中用时记录（`eventNumber==0` 且结束时刻未设），infer 与 deliver MUST 省略该根下全部叶子的下次 `nextAt`，包括正在计时的叶子和同根其它叶子。
- 进行中 `activeEtas` MUST 仍可给出。其它未在进行中的根 MUST 仍可给出下次 `nextAt`。
- 该根计时停止并再次推理后，MUST 恢复按既有规则给出下次 `nextAt`。
- **BREAKING（出口）**：进行中根不再返回下次 `nextAt`。
- Go 写回 MUST 把 Python 因此省略的叶子从展示与 pending 拿掉，MUST NOT 因旧展示仍有该叶而留下 `nextAt`。`activeEtas` 仍写回。
- 基础轨本地预测 MUST 同样不给出该根下次时刻。选用 Pro 时，快照无该根 `nextAt` 则卡面、首页提示、三小时条与小组件 MUST NOT 再读到该根下次时刻。
- 用户问该根或该叶下一次何时，且该根正在进行时，MUST 按进行中回答：有正预计结束则说结束时刻，否则只说正在进行。MUST NOT 用冷路径间隔算法编造下一次开始时刻。
- 预约不套这道省略。不改估计器、`MODEL_VERSION`、2 小时改猜、12 小时省略。不编写测试文件。不部署，除非用户明确要求。

## Capabilities

### New Capabilities

（无。进行中省略下次时刻仍归入既有 `prediction` / `protocol-contracts`。）

### Modified Capabilities

- `prediction`：进行中根省略下次 `nextAt`；同根叶子一并省略；ETA 仍给；停止后恢复；问答按进行中回答。
- `protocol-contracts`：infer/deliver 与 Go 写回在进行中根上省略下次 `nextAt`，并保留 `activeEtas`。

## Impact

- `prediction/trainer.py`、`prediction/service.py`：推理出口按进行中根省略叶子 `nextAt`。
- `app/feeding/graphs/nodes/speak_predict.py` 与预测问答：问下一次时若该根正在进行，改走进行中回答。
- 兄弟仓 `go_ai_talk`：写回省略这些叶子的展示与 pending，保留 `activeEtas`。
- 兄弟仓 `flutter_ai_talk`：基础轨不给出进行中根下次时刻；Pro 覆盖后首页提示等不再读到该根 `nextAt`。
- 主规格尚未合并按叶出口、过点持有与 12 小时省略；本 delta 按现网叶子出口来写。前序未归档 change 不在本变更归档。
- 需发版：`python-prediction`、`python-ai-talk`、Go voice、Flutter App。不升模型版本。
