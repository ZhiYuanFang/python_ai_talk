# Proposal

## Why

按叶时刻头已经会参考影响名单里的其它事件，但原因里的本来预计仍是「截至该叶上次开始」的混合推理。上次开始前已经进入特征的其它事件不会被拿掉，所以本来预计并不是单看当前事件的值。有参考其它事件的结果，需要同时说明综合了哪些因素，以及没有这些因素时本来会预计什么。

## What Changes

- 本来预计 MUST 用同一套按叶模型，推理时只留该叶自己的记录再推一次。系统 MUST NOT 另训只看自身的对照头，MUST NOT 再把截至上次开始的混合窗当作本来预计。
- 出口 `nextAt` 与 expect MUST 仍为参考了该叶自身与影响名单之后的综合结果。
- 当次综合推理实际用到其它可见事件时，原因 MUST 说明这些综合因素，最多 3 条，且 MUST 可含该叶上次开始之前、仍进入当次特征的其它可见记录。
- 空名单，或当次特征没有其它可见事件时，本来预计 MUST 等于当前预计，MUST NOT 编造综合因素。
- 只看自身给不出合法时刻时，该叶综合出口 MUST 仍保留；本来预计 MUST 暂缺，MUST NOT 编造数字。
- 本来预计有把握时 MUST 同时给出只看自身的用量或用时。
- Hub 与 Flutter 原因展示 MUST 把本来预计读成只看自身的值，把其它事件读成综合因素。
- 不改估计器、`MODEL_VERSION`、影响名单训练口径、进度告警、进行中 ETA 原因。不编写测试文件。不部署，除非用户明确要求。

## Capabilities

### New Capabilities

（无。本来预计与综合因素仍归入既有 `prediction` / `protocol-contracts`。）

### Modified Capabilities

- `prediction`：本来预计改为同一模型、推理时拿掉其它事件；有跨事件参考时原因须给出综合因素。
- `protocol-contracts`：原因对象里的本来预计与综合因素字段语义变更；Hub 与 Flutter 按新口径展示。

## Impact

- `prediction/reason.py`、`prediction/trainer.py`：只看自身再推理、综合因素候选与摘要。
- 兄弟仓 `go_ai_talk`：Hub `history.html` 原因文案。
- 兄弟仓 `flutter_ai_talk`：Pro 卡原因文案。
- 主规格尚未合并钟点原因、按叶时刻头与影响名单；本 delta 按现网叶子出口与已有原因字段来写。前序未归档 change 不在本变更归档。
- 需发版：`python-prediction`、Go voice（含 Hub 静态页）、Flutter。不升模型版本。
