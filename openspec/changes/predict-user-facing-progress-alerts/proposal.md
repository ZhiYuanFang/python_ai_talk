# Proposal

## Why

进度告警已经会进 Pro 展示，但给家长看的仍是内部口径：判断时刻写成 `01-02 12:46`，文案只说进度偏高或偏低，弹窗还露出 `code`。用户已确认：告警是给用户看的，时间用相对日且不写年，说法要通俗并带上今天实际值和往常大概值，客户端不展示 code，每条告警要带该事件 logo 和事件色。

## What Changes

- 非预约 CUD 进度告警的 `message` MUST 改成家长能懂的话：点名该根，写出今天到判断时刻的实际值与往常大概值，并说明比平时多还是少。MUST 仍点名判断时刻。MUST NOT 写就医。
- 一条告警只讲一项：该根往常用量大于 0 时优先讲用量；否则往常用时大于 0 时讲用时；否则讲次数。偏离超过 30%、往常接近 0 不警告、只在 CUD 重算，这些既有口径保持不变。
- 告警 MUST 仍带结构化字段，并新增指标种类、今天值、往常值和单位，供客户端排版。`code` 仍留给机器，MUST NOT 要求客户端展示。
- Flutter 卡底与弹窗 MUST 把判断时刻显示为相对日加时分，MUST NOT 写年，MUST NOT 展示 `code` 或 `level`。每条告警 MUST 带该根 logo 和事件色。
- Hub 运维总览 MAY 继续展示 `code`。不改 30% 阈值、进度头、`MODEL_VERSION`、基础轨。不编写测试文件。不部署，除非用户明确要求。

## Capabilities

### New Capabilities

（无。面向用户的进度告警仍归入既有 `prediction` / `protocol-contracts`。）

### Modified Capabilities

- `prediction`：CUD 进度告警改为通俗对照今天与往常的数字说明；客户端按相对日展示且不露 code，并带事件 logo 与事件色。
- `protocol-contracts`：infer/deliver 与 Pro 展示告警可解析指标种类、今天值、往常值和单位；客户端展示不依赖 `code`。

## Impact

- `prediction/alerts.py`：按用量、用时、次数优先序生成带数字的通俗 `message`，并写出新字段。
- 兄弟仓 `go_ai_talk`：写回与快照透传新字段；Hub 可继续显示 code。
- 兄弟仓 `flutter_ai_talk`：卡底与弹窗改相对日、藏 code、加 logo 与事件色。
- 主规格尚未合并 CUD 进度告警；本 delta 按现网进度告警来写。前序未归档 change 不在本变更归档。
- 需发版：`python-prediction`、Go voice（含 Hub 静态页若透传字段）、Flutter App。不升模型版本。
