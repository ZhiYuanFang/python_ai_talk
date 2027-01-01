# Proposal

## Why

version 14 已让时刻头直接给出完整时刻，特征也按影响名单过滤。但所有叶子仍共用一份时刻头，叶子身份几乎分不开。线上配方奶中位间隔约 5 小时，推理却被推到约 23 小时后。每个事件的下一次需要按自己的钟点习惯来估，并且只把该叶影响名单里的事件当作预估考虑。

## What Changes

- 时刻头 MUST 按叶分开拟合。每叶只使用该叶自己的时刻样本，MUST NOT 再把各叶样本倒进同一个共享时刻头。
- 每叶时刻头 MUST 仍直接学习并给出该叶下一次完整时刻。出口 `nextAt` MUST 等于该叶时刻头给出的时刻。系统 MUST NOT 用共享头、其它叶的头、中位数或间隔补点。
- 每叶学习与推理 MUST 只考虑该叶自身，以及该叶 `influenceEventIds` 列出的事件。空名单 MUST 只考虑自身。名单外事件 MUST NOT 进入该叶时刻特征、中间样本或原因影响。
- 某叶时刻样本不足或给不出晚于 `lastStart` 的合法时刻时 MUST 省略该叶，MUST NOT 借用其它叶的时刻头。
- 用量头、用时头仍按叶拟合；它们的特征继续遵循同一份影响名单。
- **BREAKING（模型文件）**：时刻头改为按叶存储后，`MODEL_VERSION` 升到 15。盘上 version 14 及更早文件视为旧模型，满 30 条后的下一次 train/infer/deliver 按近窗重建。
- 不改基础轨、预约、进度告警口径、原因叙事句式。不编写测试文件。不部署，除非用户明确要求。

## Capabilities

### New Capabilities

（无。按叶时刻头与影响名单预估仍归入既有 `prediction` / `protocol-contracts`。）

### Modified Capabilities

- `prediction`：时刻头按叶分开；每叶下一次只根据自身与影响名单预估；version 14 模型作废重建。
- `protocol-contracts`：只读状态的时刻更新次数改为各叶时刻头样本数之和；成功响应仍按叶给出直接时刻。

## Impact

- `prediction/trainer.py`、`prediction/service.py`、`prediction/settings.py`：按叶时刻头、按叶取样与推理、`MODEL_VERSION=15`。
- 影响名单过滤沿用现有 `influenceEventIds` 与可见集合，不改 Hub 配置页。
- 主规格仍有共享时刻头、跨叶全可见钉扎等旧文；本 delta 按现网叶子出口、上次开始查询锚与影响名单来写。
- 需发版：`python-prediction`。部署后须重建 version 14 模型。Go 与 Flutter 不因本变更改展示字段。
