# Design

## Context

见 `proposal.md`。当前 `infer_online` 对窗内已出现的今日桶，在间隔头给出正间隔时写出 `nextAt`；给不出则省略。`deliver` 把这些事件整表写入 Pro pending/展示，并合并预约。`alerts.py` 在 `now > nextAt` 时产出 `overdue`（level 3）。Flutter 推演开关只写本机 `forecast_disabled_event_ids_v1`，基础轨组 pending 时本地丢掉关闭根，但关开关本身不立刻 PUT pending。Pro 写键看不见这份集合。叫醒消费会再读 Redis pending，事件不在列表中则按 stale 跳过。

## Goals / Non-Goals

**Goals:**

- 模型已给出正 `nextAt` 的开启已发生桶进入 Pro 写键结果。
- 关闭根集合可被 Python 在 deliver 时读到，关/开开关立刻重写 Pro 键。
- 预警不再出现 `overdue`。

**Non-Goals:**

- 不在模型失败时用中位数、亲和或默认间隔补 `nextAt`。
- 不把关闭根从学习样本中剔除。
- 不因关推演删除 `activeEtas`。
- 不改估计器、今日桶、ML 窗、亲和禁令。
- 不把开关改成按 `wxId` 存储。

## Decisions

1. **覆盖只保证「已算出」的开启桶**  
   继续沿用「给不出正间隔则省略」。覆盖要求是：推演开启、窗内已发生、模型正间隔三者同时成立时，该桶必须出现在 Pro `events`。禁止为盖满而补数。  
   备选：两次以上发生时用中位数补。探索已否决。

2. **关闭集合放 Redis，按宝宝一份**  
   建议键 `voice:predict:forecastoff:{deviceNo}`，JSON 为根 `eventId` 数组，无 TTL。Go 在已登录上报时覆盖写入。键缺失视为空集合。Python deliver 只读该键。  
   备选：每次 deliver 由 Go 把集合放进请求体。否决，CUD 通知也必须带上最新集合，漏传会把已关闭根写回 pending。  
   备选：Go 在 Python 写键后再过滤。否决，Pro 键权威在 Python。

3. **上报 API**  
   建议 `PUT /device/api/predict/forecast-off`，body：`deviceNo` + `eventIds`（根 id 全量）。成功后若仍有有效 Pro 绑定，Go 异步 `NotifyPredictProDeliver(..., mutation=none)`。HTTP 立即返回。  
   Flutter 在关/开开关、以及启动后首次读到本地关闭集合时上报，避免服务端空集合与本机不一致。  
   基础轨 pending 仍由 Flutter 本地过滤；本变更不强制关开关立刻 PUT 基础 pending。

4. **过滤发生在 deliver 写键，不发生在学习**  
   推理仍对全量窗内桶计算。写 pending/展示/`alerts` 前：关闭根若为合并根或无子根，去掉该 `eventId`；若为非合并有子根，去掉 `catalog.root_id == 该根` 的子桶；关闭预约根则跳过 `_merge_appointments` 中该项。`alerts.eventId` 按同一规则过滤。`activeEtas` 保留。  
   `infer` JSON 可不按关闭集合过滤，因语音问答读的是 Redis pending；选用 Pro 时关闭事件会走空格子/算法兜底，且不得称为 Pro 预测。

5. **去掉 overdue，保留偏离码**  
   `build_alerts` 删除 `now > nextAt` 分支。`long_gap` 仍要求 `now <= nextAt`，因此过期后该桶通常不再出现在预警里。这是有意的：超时交给卡片，预警只报尚未到期的节律偏离。

6. **关开关后的旧延时消息**  
   不主动扫 MQ 撤消息。pending 重写后，fire 时匹配失败即 Ack 跳过，与现网 stale 处理一致。

## Risks / Trade-offs

- [Flutter 未上报，服务端集合为空] → 启动与每次开关都上报；deliver 在集合缺失时按全开，与升级前行为兼容，但关推演在上报成功前仍可能提醒。  
- [多设备互相覆盖关闭集合] → 与现有本机开关、按宝宝 pending 同一模型；接受最后写入覆盖。  
- [关闭集合 Redis 读失败] → 本次 deliver 失败，保持上一份展示，避免把已关闭根重新写进 pending。  
- [兄弟仓未同步] → 仅发 Python 时关推演仍进 Pro pending。发布顺序：先 Go 上报与存键，再 Flutter 上报，最后或同时 Python 过滤与去 overdue。  
- [infer 仍可能返回 overdue] → 本变更同时改 `build_alerts`，infer 与 deliver 共用该函数。

## Migration Plan

1. 先发布 Go：关闭集合键与 PUT API；上报后 `mutation=none` deliver。  
2. 再发布 Flutter：开关与启动上报。  
3. 再发布 `python-prediction`：读关闭集合过滤写键；去掉 `overdue`。  
回滚：prediction 恢复过滤与 overdue；Go/Flutter 可停上报，旧客户端忽略新 API。残留关闭集合键可按前缀删除。

## Open Questions

（无。覆盖不补时刻、关推演一起拿掉、预警去掉 overdue 已在探索中确认。）
