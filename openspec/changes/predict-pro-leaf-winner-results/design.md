# Design

## Context

见 `proposal.md` 的 Why。当前 `prediction/trainer.py` 在叶子推理后把胜出结果改写成根：`eventId`/`title` 用根，有子时才另写 `leafEventId`。`prediction/service.py` 原样装饰这些根条目。Go `predict_pro_writeback.go` 对非根 `eventId` 直接跳过裁定，pending/快照也没有 `rootEventId`。Flutter Pro 覆盖按根 `row.eventId` 取桶，卡头标题用根 `row.eventName`；logo 虽跟 `prediction.eventId`，但覆盖后又把 `prediction.eventId` 写成了根。问答 next 通道问根认根 `eventId`，问子认 `leafEventId`。

约束：每个根仍至多一条；训练与模型版本不动；预约根、基础轨 `mergePredict` 不动。兄弟仓 Go/Flutter 是产品路径，apply 时要一起改。

## Goals / Non-Goals

**Goals:**

- Python/Go JSON 给出胜出叶子自己的 `eventId`、`title`、时刻与 expect，并显式带 `rootEventId`。
- Flutter Pro 卡仍按根一张，但标题、logo、上次发生、expect 跟该叶子；标题示例为「配方奶」。
- 1 小时裁定、关推演过滤、漏记点按 `rootEventId`，胜出子更换时仍只有一根一条。

**Non-Goals:**

- 不改估计器、特征、`MODEL_VERSION`、unix 秒闸、30 条门槛。
- 不改预约约定时刻，不改基础轨非合并子卡出口。
- 不归档进行中的 `predict-tree-root-events`。
- 不编写测试文件。

## Decisions

### 1. 出口身份改为叶子，根只作分组键

有子时出口保留胜出叶子原身份：`eventId`/`title`/`lastStart`/`nextAt`/expect 都属于该叶。每条显式写 `rootEventId`；无子时 `rootEventId=eventId`。不再把 `eventId`/`title` 改成根。

备选：继续根 `eventId`，只把 `title` 改成叶子名。否决，因为卡面、logo、问答和上次发生都应按叶子身份取数，根 `eventId` 会继续误导客户端。

### 2. `leafEventId` 过渡保留且等于叶子 `eventId`

新契约以 `eventId` + `rootEventId` 为准。写出时 MAY 同时带 `leafEventId=eventId`，让尚未改完的旧问答/旧快照解析不立刻全断。新消费者 MUST 优先读叶子 `eventId` 与 `rootEventId`，MUST NOT 再依赖「根 eventId + leafEventId」。

备选：立刻删掉 `leafEventId`。否决，滚动发布时旧 pending 仍可能在 Redis。

### 3. 1 小时与关推演按 `rootEventId`，兼容旧根形状

Go 写回、pending 过滤、上一份展示索引 MUST 用 `rootEventId`；缺省时才回退目录把 `eventId` 归根。这样胜出子从母乳换成配方奶时，仍按同一根留旧/换猜，不会留下两条。关闭集合仍存根 id。旧 Redis 若仍是根 `eventId`，按根完成当次裁定后改写成叶子身份。

备选：继续用 `eventId` 当裁定键。否决，叶子 id 会被现有「非根则跳过」逻辑丢掉，或同一根换胜出子后变成两条。

### 4. Flutter 用 `rootEventId` 对根卡，卡面跟叶子

行列表仍是根卡。覆盖时用快照条的 `rootEventId`（缺省再归根）找卡。`row.eventName`、`prediction.eventId`、`prediction.eventName`、上次发生标签改为叶子名；logo/色跟叶子。关推演开关仍用根 id。预约卡不走这套覆盖。

备选：把 Pro 行拆成叶子卡。否决，用户已明确卡片维度仍按根。

### 5. 问答：问叶认 `eventId`，问根认 `rootEventId`

next 通道问配方奶只命中该叶 `eventId`（兼容旧 `leafEventId`）。问喂养命中 `rootEventId`（兼容旧根 `eventId`）。问母乳而当前胜出是配方奶时不得误报。`parentEventName` 仍是根权威名，供根名反推。告警 `eventId` 随叶子结果；客户端过滤关闭根时继续按目录归根。

### 6. 不升模型版本

这是出口身份与展示契约，不是估计器或特征变化。盘上 version 9 文件继续可用。

## Risks / Trade-offs

- [旧快照仍是根 `eventId`] → 写回与 Flutter/问答对缺 `rootEventId` 做归根回退；下一次成功写回后改成叶子身份。
- [Go 仍跳过非根 `eventId`] → 裁定循环改按 `rootEventId`，禁止再因叶子 id 丢条。
- [胜出子更换导致 pending 两条] → 索引、漏记、1 小时一律按根。
- [三仓不同步发版] → 先发能写出/保留 `rootEventId` 的 Python 与 Go，再发 Flutter 标题与问答；未齐时靠 `leafEventId` 与归根回退过渡。
- [基础轨子卡与 Pro 叶子结果字段混用] → 基础轨 merge 规则保持不变；只改 Pro 覆盖路径。

## Migration Plan

1. 改 `prediction` 出口：保留叶子身份，补 `rootEventId` 与叶子 `title`。
2. 改 Go 客户端、写回、pending、快照 GET：解析并写回 `rootEventId`，裁定与关推演按根。
3. 改 talk 问答匹配。
4. 改 Flutter Pro 快照解析与卡头标题。
5. 同时部署 `python-prediction`、Go voice、talk、Flutter。回滚时恢复根形状出口；模型文件无需重建。

## Open Questions

（无。标题跟叶子、写回显式 `rootEventId`、卡仍按根，均已由用户锁定。）
