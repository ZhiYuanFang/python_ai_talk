# Proposal

## Why

当前 Pro 出口已经按根选出胜出子，却把结果重新写成根身份：`eventId`/`title` 是「喂养」，子身份只藏在 `leafEventId`。Flutter 卡片按根拆，但卡面要展示对应叶子的标题、上次发生、expect 与标识；根名会让卡头仍显示「喂养」而不是「配方奶」。写回、1 小时裁定、关推演若只认根 `eventId`，叶子结果又找不到所属根。用户要求返回叶子自己的预测结果，标题也改成叶子名，写回 JSON 显式带 `rootEventId`。

## What Changes

- **BREAKING（Pro 结果身份）**：Python 预测 JSON、Go 写回后的展示与 pending，每个非预约根仍至多一条，但该条 MUST 是胜出叶子自己的结果。有子时 `eventId`、`title`、`lastStart`、`nextAt`、expect MUST 属于该叶子（例如配方奶）。无子的根用自己。每条 MUST 显式带 `rootEventId`，即使无子也等于自身。系统 MUST NOT 再把有子根的 `eventId`/`title` 改写成根。
- **BREAKING（标题）**：Flutter Pro 卡头标题 MUST 跟该条叶子名，有子胜出配方奶时 MUST 显示「配方奶」。卡仍按根一张；分组、关推演开关仍按根。上次发生标签、logo/色、expect 也 MUST 跟该叶子。
- Go 1 小时裁定、pending 过滤关推演根、漏记点 MUST 按 `rootEventId` 分组，MUST NOT 把叶子 `eventId` 当成根而跳过写回。写回 MUST 保留叶子 `eventId`/`title` 与显式 `rootEventId`。
- 问答 next 通道：问叶子按该条 `eventId` 匹配；问根按该条 `rootEventId` 匹配。系统 MUST NOT 再要求问叶子只能靠根条目上的 `leafEventId`。
- `leafEventId` MAY 继续写出且等于该条叶子 `eventId`，便于过渡；产品身份以叶子 `eventId` + 显式 `rootEventId` 为准。
- 估计器、特征、`MODEL_VERSION`、unix 秒、30 条门槛、预约根约定时刻、基础轨 `mergePredict` MUST 保持现状。本变更只改 Pro 出口身份与卡面展示。
- 进行中的 `predict-tree-root-events` 仍未归档；本变更修正其刚合并的根形状出口，不代替归档。

## Capabilities

### New Capabilities

（无。叶子结果身份、显式 `rootEventId`、Pro 卡头标题仍归入既有 `prediction`。）

### Modified Capabilities

- `prediction`：Pro JSON/写回/pending 改为胜出叶子结果并显式带 `rootEventId`；卡头标题改成叶子名；1 小时与关推演按根；问答按叶子 `eventId` 与根 `rootEventId` 匹配。
- `protocol-contracts`：成功 JSON 与写回字段改为叶子 `eventId`/`title`，并 MUST 显式含 `rootEventId`。
- `runtime-platform`：prediction 读目录亲子关系，用于填 `rootEventId` 并选出胜出叶，仍不靠 `mergePredict`。

## Impact

- `prediction/trainer.py`、`prediction/service.py`、`prediction/catalog.py`：出口保留叶子身份，补 `rootEventId`，标题用叶子名。
- `app/feeding/services/predict_qa.py`：问叶子匹配 `eventId`，问根匹配 `rootEventId`。
- 兄弟仓 Go：prediction 客户端、写回、pending、快照 GET 解析并写回 `rootEventId`；裁定与关推演按根，不再因非根 `eventId` 丢条。
- 兄弟仓 Flutter：Pro 快照按 `rootEventId` 对上根卡；卡头、logo、上次发生跟叶子结果；标题显示叶子名。
- 不升模型版本，不编写测试文件。需同时发版 `python-prediction`、talk 问答、Go 写回与 Flutter Pro 页。
