# Tasks

## 1. Python 叶子结果出口

- [x] 1.1 推理汇总后保留胜出叶子身份：有子时 `eventId`/`title`/`lastStart`/`nextAt`/expect 跟该叶，并显式写入 `rootEventId`；无子时 `rootEventId` 等于自身。可同时写出 `leafEventId` 且等于该叶 `eventId`。用喂养根下配方奶早于母乳的推理 JSON 核对：只有喂养根对应一条，`eventId` 为配方奶，`title` 为「配方奶」，`rootEventId` 为喂养，`nextAt` 等于配方奶自己的时刻
- [x] 1.2 装饰与告警跟随叶子结果：出口不再把有子根改写成根名；告警 `eventId` 与文案用该叶。用同一份配方奶胜出 JSON 核对装饰后仍带叶子 `eventId`、叶子 `title` 与 `rootEventId`，且没有把 `eventId` 改回喂养
- [x] 1.3 `MODEL_VERSION`、估计器与特征保持现状。用代码路径核对本次只改出口身份字段，version 9 文件仍可加载推理

## 2. talk 问答匹配

- [x] 2.1 next 通道问叶子按 pending `eventId` 匹配，兼容旧 `leafEventId`；问根按 `rootEventId` 匹配，兼容旧根 `eventId`。用分别指向配方奶与喂养的匹配路径核对都能命中同一条叶子 pending
- [x] 2.2 问兄弟叶时不得误报当前胜出叶。用当前胜出为配方奶、问句指向母乳的路径核对不把该条当作母乳命中

## 3. Go 写回与契约字段

- [x] 3.1 prediction 客户端、pending、展示快照增加 `rootEventId` 读写，写回保留叶子 `eventId`/`title`、`rootEventId`、可选 `leafEventId` 与 expect。用喂养根配方奶胜出的写回 JSON 核对展示与 pending 显式含 `rootEventId`，且 `eventId`/`title` 仍是配方奶
- [x] 3.2 1 小时裁定、漏记点、关推演过滤改为按 `rootEventId` 分组；缺省时才把 `eventId` 归根。禁止再因非根 `eventId` 跳过该条。用胜出子从母乳换成配方奶且旧猜已超 1 小时的写回核对：该根仍只有一条，身份是配方奶
- [x] 3.3 快照 GET 与内部 imminent/active GET 把 `rootEventId` 透出给客户端。用 Pro 快照响应核对有子条含叶子 `eventId` 与 `rootEventId`

## 4. Flutter Pro 卡面

- [x] 4.1 Pro 快照解析 `rootEventId`，覆盖时用它把叶子结果对上根卡；缺省再按目录归根。用 `eventId` 为配方奶、`rootEventId` 为喂养的快照核对喂养卡仍能带上该结果
- [x] 4.2 Pro 卡头标题、logo/色、上次发生与 expect 改为跟胜出叶子；有子胜出配方奶时标题为「配方奶」。预约卡与基础轨卡面保持原样。用 Pro 喂养卡核对标题不是「喂养」，关推演开关仍按根

## 5. 联调核对

- [x] 5.1 一次完整 Pro 刷新或 CUD 写回后，核对 Python JSON、Go 展示/pending、Flutter 卡头三者身份一致：配方奶叶子结果 + 显式 `rootEventId`。基础轨与预约卡不受影响
- [x] 5.2 列出需发版进程：`python-prediction`、talk 问答、Go voice、Flutter Pro 页。核对未升模型版本，旧 version 9 文件无需重建

## Workflow follow-up

- 用户要求归档时再归档本变更，也再处理仍未归档的 `predict-tree-root-events`。
- 归档时合并本 delta；若实现阶段已写妥主规格，可 `--skip-specs` 后删除本 change 目录。默认不保留 `openspec/changes/archive/`。
- 部署后对已开通 Pro 的宝宝触发一次 infer、deliver 或快照刷新，旧 Redis 根形状条目才会被写成叶子身份。
- 本仓 apply 先完成 Python 与 talk 问答；Go / Flutter 任务需在对应兄弟仓落地后再做联调。
