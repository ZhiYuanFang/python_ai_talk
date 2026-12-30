# Tasks

## 1. Python 时刻样本与按叶出口

- [x] 1.1 时刻头改为发生后查询点：处理到混合记录时刻 `t` 后，对已发生且后面还会再出现的叶子，用含当前条的历史和查询锚 `t` 收集样本，标签为下一次真实 `startTime - t`。两次发生之间若还有其它记录，禁止只留上次发生瞬那一条间隔样本。用配方奶 12:00、13:00 其它记录、下次 15:10 的重建路径核对存在查询锚 13:00、标签对准 15:10 的样本
- [x] 1.2 观察间隔仍单独记入告警用 `bucketGaps`，不得再当作时刻头标签。用同一重建路径核对间隔列表仍可算出中位，时刻头 `y` 已是剩余时间
- [x] 1.3 推理继续以当前时刻为查询锚，出口还原 unix 秒 `nextAt`。`infer_online` 不再按根只留胜出叶：有子时每个能给出未来时刻的叶子各一条，并写叶子 `eventId`/`title`/`lastStart`/expect 与显式 `rootEventId`。用喂养根下配方奶与母乳都能给出时刻的推理 JSON 核对两条都在，且配方奶 `nextAt` 等于它自己的时刻
- [x] 1.4 `MODEL_VERSION` 升到 10；version 9 及更早文件触发重建，只读 status 报未完成。用盘上 version 9 文件的 infer 路径核对会重建，status 的 `trained` 为假

## 2. talk 按事件读 Go 缓存

- [x] 2.1 next 通道问叶子匹配该叶 pending `eventId`，兼容旧 `leafEventId`；问根匹配 `rootEventId` 并取最近未来 `nextAt`。用 pending 同时含配方奶与母乳的路径核对：问配方奶命中配方奶，问喂养命中更早那叶
- [x] 2.2 问母乳时使用母乳自己的条目，不得播报配方奶。用同一份 pending 核对问母乳的 `nextAt` 来自母乳条
- [x] 2.3 next 通道叶子未命中时，禁止亲属回落到父根或同根胜出条。用 pending 没有母乳、但有配方奶的路径核对不会改口播喂养或配方奶
- [x] 2.4 用量用时按所问叶子读该叶格子；缺格仍走既有近 7 日，且不得称为 Pro。用问母乳用量且 pending 仅有配方奶用量的路径核对不把配方奶用量念成母乳

## 3. Go 按叶写回与 pending

- [x] 3.1 prediction 客户端、展示与 pending 按叶子 `eventId` 保存每条结果，保留 `rootEventId`、可选 `leafEventId` 与 expect。用 Python 同时给出配方奶与母乳的写回 JSON 核对展示和 pending 两条都在
- [x] 3.2 1 小时裁定、漏记点、真记下作废改为按叶进行。用配方奶刚记下、母乳未记下的写回核对：配方奶旧猜作废，母乳仍按自己的 1 小时规则
- [x] 3.3 关推演仍按根：关闭喂养后 pending 去掉该根全部叶子，展示可留。用关闭喂养后的写回核对待办不含配方奶和母乳，展示仍可含它们
- [x] 3.4 pending 全量叶子按条投递延时叫醒；告警按裁定后的各叶 `nextAt` 计算。用两条可调度叶子写回核对会分别投递，告警 `eventId` 跟对应叶子

## 4. Flutter Pro 卡面

- [x] 4.1 Pro 快照按 `rootEventId` 收集同根多叶，根卡取 `nextAt` 最早叶，并列取较小 `eventId`。用快照同时含配方奶与母乳且配方奶更早的数据核对喂养卡仍只有一张，并对上配方奶
- [x] 4.2 卡头标题、logo/色、上次发生与 expect 跟该最早叶子；关推演开关仍按根。用喂养卡核对标题为「配方奶」，基础轨与预约卡保持原样

## 5. 联调核对

- [x] 5.1 一次完整 Pro 刷新或 CUD 写回后，核对 Python JSON、Go 展示/pending 同时含同根各叶；Flutter 卡面只显示该根最早叶；talk 问母乳答母乳、问喂养答最早叶
- [x] 5.2 列出需发版进程：`python-prediction`、talk、Go voice、Flutter。核对已升 `MODEL_VERSION` 到 10，部署后须重建 version 9

## Workflow follow-up

- 用户要求归档时再归档本变更，也再处理仍未归档的 `predict-integer-expect-amount`、`predict-pro-leaf-winner-results`、`predict-tree-root-events`。
- 归档时合并本 delta；若实现阶段已写妥主规格，可 `--skip-specs` 后删除本 change 目录。默认不保留 `openspec/changes/archive/`。
- 部署后对已开通 Pro 的宝宝触发一次 infer、deliver 或快照刷新，version 9 文件才会重建，旧 Redis 一根一条才会改成按叶全量。
- 本仓 apply 先完成 Python 与 talk；Go / Flutter 任务需在对应兄弟仓落地后再做联调。
