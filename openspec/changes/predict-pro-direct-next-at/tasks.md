# Tasks

## 1. python-prediction 直接猜完整时刻

- [x] 1.1 将时刻头改为学习相对查询锚的下一次完整时刻，内部按小时缩放，出口还原为与 `startTime` 相同的 unix 秒；确认推理 JSON 的 `nextAt` 不再由 `lastStart + interval` 得到
- [x] 1.2 推理特征加入当前时刻（小时、星期、该桶已过时长），查询锚在推理时取当前时刻；用同一份历史在不同当前时刻各推理一次，确认特征确实随现在变化
- [x] 1.3 原料 `events` 只保留 `nextAt > now` 的桶，给不出未来时刻则省略；确认过点后的成功响应不再把已过点旧猜当作该桶 `nextAt`
- [x] 1.4 用量/用时头保持直接猜；`MODEL_VERSION` 升为 5，version 4 及更早视为不可推理。确认 status 对 version 4 文件 `trained=false`，满 30 条后的 infer/deliver 会重建
- [x] 1.5 `infer`/`deliver` 成功只返回 JSON，不再写 Pro Redis、不投递延时、不 PUBLISH、不回调 after-write。手工调一次 deliver，确认响应有预测且 Redis 展示键内容未被 Python 改写
- [x] 1.6 同步本仓主规格中与本变更对应的 prediction / protocol-contracts / runtime-platform 条文，确认不再保留「上次 + 正间隔」与「Python 权威写 Pro 键」

## 2. Go 统一写回与 1 小时裁定

- [x] 2.1 在 `go_ai_talk` 实现按宝宝统一写回：向 Python 取 JSON，读上一份展示，按桶裁定 `nextAt`，读关闭集合过滤，合并预约，写 pending/alerts/display/activeEtas，投 `rail=pro` 延时，Refresh LA，PUBLISH。确认 Python 成功后这些键由 Go 写成
- [x] 2.2 实现 1 小时表：未超过 3600 秒留旧；`now - oldNextAt > 3600` 才换新或省略；无旧有新则用新；正好 3600 秒仍留旧。用固定旧展示与原料 JSON 手工走这四条
- [x] 2.3 预约不滚动；`activeEtas` 不套 1 小时；关推演根在写回前去掉；换猜时追加漏记点且最多 3 个，真记下后清空该桶漏记点。确认展示 JSON 能读到 `missedTips`
- [x] 2.4 预警按裁定后的展示 `nextAt` 计算，且不含 `overdue`。确认留旧超时点时不会按 Python 新时刻提前改预警
- [x] 2.5 `GET` Pro 快照仍立即返回旧展示，返回后异步统一写回；同一宝宝写回单飞。确认 GET 不等待 Python，写回完成后 SSE 能收到新帧
- [x] 2.6 history CUD、forecast-off、ensure、切到 Pro 全部改走 Go 写回；HTTP 仍立即返回。CUD 仍先作废 Pro pending。确认这四条不再依赖 Python 写键
- [x] 2.7 CUD 后该桶已有新真实发生时立即作废旧猜；写回失败时 pending 保持空且不用基础轨回填。同步 Go 仓 prediction / history-feeding 相关规格与 runbook 中的写键权威说明

## 3. Flutter 展示

- [x] 3.1 Pro 快照解析并展示最多 3 个 `missedTips`，卡上文案沿用「可能漏记」。确认换猜后的 Pro 卡能看到被替换的旧时刻
- [x] 3.2 非合并 Pro 卡在有 expect 时显示用量与用时，不再要求超时才显示用量，也不再隐藏用时。确认未超时卡也能看到预计用量或用时
- [x] 3.3 刷新仍先 GET 再挂 SSE；SSE 帧继续覆盖内存快照。同步 Flutter 仓 prediction 规格中的用量/用时与漏记展示条文

## 4. 对照规格手工收口

- [x] 4.1 按本 change 的 prediction / protocol-contracts Scenario 手工核对：直接时刻、Python 不写键、刷新先回缓存、未满 1 小时留旧、超过 1 小时换新、真记下作废、预约不滚、进行中不套 1 小时、漏记最多 3 个、关推演过滤、CUD/ensure/切轨均由 Go 写回
- [x] 4.2 确认没人刷新且无 CUD/关推演/ensure/切轨时，满 1 小时不会自行改写 Pro 键

## Workflow follow-up

- 用户要求归档时再合并 delta 并删除本 change 目录。
- 兄弟仓规格在实现阶段同步；本仓归档不代替 `go_ai_talk` / `flutter_ai_talk` 的规格收口。
