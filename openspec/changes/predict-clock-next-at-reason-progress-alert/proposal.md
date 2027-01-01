# Proposal

## Why

Pro 时刻头出口虽是 unix 秒 `nextAt`，内部仍回归「从该叶上次开始再过多少秒」，再加成钟点。特征里还有 tape 间隔、该叶上次间隔和已过时长。原因与告警继续用中位间隔说话，家长看不到模型因其它记录改了预测，也看不到今天此刻相对往常进度是否明显偏离。护理留意入口已下架，Pro 告警需要接上「提醒家长关注对应事件」这件事。

## What Changes

- 时刻头 MUST 直接学习并给出下一次真实开始的完整时刻。标签 MUST 为该次 `startTime` 本身，或相对固定原点的钟点编码。出口 `nextAt` MUST 等于时刻头给出的该时刻。系统 MUST NOT 再以剩余秒或间隔为标签，MUST NOT 用 `lastStart + 剩余秒` 还原。
- 时刻特征 MUST 使用各条记录自己的开始钟点、用量、用时与叶子身份。系统 MUST NOT 再把相邻间隔、该叶上次间隔、已过时长写入时刻特征。查询锚仍钉该叶上次开始；上次开始之后的其它记录仍可改变 `nextAt`。自己开始样本与中间样本都保留，标签改为下一次完整时刻。
- 原因 MUST 对齐时间点。本来预计 MUST 取该叶上次开始之后、其它记录出现之前的那次推理。其它事件最多展示 3 条。说法 MUST 能表达：本来预计某时刻及用量或用时，因为出现某些情况，综合行为习惯后调整为新的时刻及用量或用时。系统 MUST NOT 再在原因里写中位间隔或 `nextAt - lastStart`。
- 告警 MUST 由模型给出该根在近 7 个上海闭合日、到本次 CUD 钟点为止的往常累计次数、用量或用时，再对比今天此刻的现状。上下浮动超过 30% 则警告，提醒家长关注该根。往常进度接近 0 时 MUST NOT 警告。告警 MUST 只在 CUD 写回时重算，MUST NOT 仅因墙钟前进而重算。告警文案 MUST 点名本次判断所依据的时刻。系统 MUST NOT 再产出 `long_gap` / `short_gap`，MUST NOT 再用中位间隔，MUST NOT 写就医。
- 出口 MUST NOT 再依赖 `medianSec` 做原因或告警。用量头、用时头仍直接学习该次用量或用时。
- **BREAKING（模型文件）**：特征、时刻标签与新增进度头之后，`MODEL_VERSION` 升到 14。盘上 version 13 及更早文件视为旧模型，满 30 条后的下一次 train/infer/deliver 按近窗重建。
- 不改基础轨近 7 日间隔算法、预约约定时刻、30 条门槛、`FEATURE_TAPE`、进行中 ETA 仍按墙钟估时。不恢复护理留意。不编写测试文件。不部署，除非用户明确要求。

## Capabilities

### New Capabilities

（无。直接时刻、钟点原因与进度告警仍归入既有 `prediction` / `protocol-contracts`。）

### Modified Capabilities

- `prediction`：时刻头直接学习下一次完整时刻且特征不再含间隔；原因改为本来预计与其它事件调整后的钟点叙事；告警改为 CUD 时按根对比今天此刻与近 7 日到该钟点的往常进度。
- `protocol-contracts`：infer/deliver 与 Pro 展示须能读到新的原因字段与带判断时刻的告警；CUD 写回采用 Python 告警，非 CUD 写回保留上一份告警。

## Impact

- `prediction/trainer.py`、`prediction/reason.py`、`prediction/alerts.py`、`prediction/service.py`、`prediction/settings.py`：钟点特征、直接时刻标签、本来预计对照、进度头、CUD 告警、`MODEL_VERSION=14`。
- 兄弟仓 `go_ai_talk`：写回保存新原因与告警；CUD 才换告警；Hub 总览展示钟点原因与带判断时刻的告警。
- 兄弟仓 `flutter_ai_talk`：Pro 卡原因与告警文案改为钟点叙事和关注提醒。
- 主规格尚未合并 laststart、中间样本与 leave-one-out 原因；本 delta 按现网叶子出口、上次开始查询锚与已有原因字段来写。前序未归档 change 不在本变更归档。
- 需发版：`python-prediction`、Go voice（含 Hub 静态页）、Flutter。部署后须重建 version 13 模型。
