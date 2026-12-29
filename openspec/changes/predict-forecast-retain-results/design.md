# Design

## Context

见 `proposal.md`。当前 Python 学习与推理已不按关闭集合裁样本；deliver 只返回 JSON。Go 写回仍在裁定前丢掉关闭根，展示、预警和 pending 一起变空。`LoadPredictForecastOffIDs` 对键缺失和坏 JSON 已当空集合，但对 Redis GET 失败返回错误，写回因此标 `forecast_off_unreadable`。Pro Live Activity 优先读展示 `events`。Flutter 已能按本机开关置灰，并在 `visibleProAlerts` 里滤关闭根。

## Goals / Non-Goals

**Goals:**

- 学习与推理不受推演开关影响；展示保留关闭根结果。
- 关闭集合只过滤推送出口，含 Live Activity 临近候选。
- 关闭集合读失败默认全开，写回继续。

**Non-Goals:**

- 不改 1 小时换猜、漏记点上限、预约不滚动。
- 不把关闭根移出学习样本。
- 不改基础轨 pending 的客户端全量写入。
- 不把上报写入失败改成成功。
- 不编写测试文件。

## Decisions

1. **展示与推送拆开写**  
   写回对 Python 给出的全部桶做 1 小时裁定，展示 `events`/`alerts` 保留关闭根。`pendingFromDisplay` 之后再按关闭集合过滤 pending，并只对过滤后的列表投延时。  
   备选：展示也删关闭根。否决，重新打开必须等下一次写回。  
   备选：展示和 pending 都保留关闭根，只在 fire 时过滤。否决，切轨补发和 LA 仍会读到关闭根。

2. **Live Activity 改读 pending**  
   Pro 临近候选改为只读 Pro pending。展示键继续给 App/Hub 快照。pending 为空时 MUST NOT 回落到展示 `events`。  
   备选：LA 读展示后再按关闭集合过滤。否决，关闭集合读失败又要在 LA 路径重复降级，且与「pending 即推送权威」不一致。

3. **读失败 fail-open**  
   写回读取关闭集合失败时记警告日志，按空集合继续。展示不标失败，Hub 不再使用 `forecast_off_unreadable` 作为写回失败。无法解析仍按现有全开。`PUT` 持久化失败仍让该次上报 HTTP 失败。  
   备选：展示继续写、pending 保持空。否决，用户要求不卡流程。  
   备选：读失败沿用上一份关闭集合。否决，上一份不一定在内存，且和「读不到就全开」不一致。

4. **Python 出口含关闭根**  
   infer/deliver JSON 不按开关省略桶。仓内若仍有关闭集合只读辅助，MUST NOT 再让推理失败。真正过滤留给 Go 推送出口。

5. **Flutter 本机隐藏、立刻恢复**  
   覆盖快照后继续按 `forecastEnabled` 隐藏倒计时、折线与告警。重新打开时用当前快照 overlay，不必等写回删根或加根。上报后仍可刷新快照，成功条件改为上报成功且卡面按本机开关显隐。

6. **关/开仍触发 mutation=none 写回**  
   关开关后立刻重写 pending，避免已投延时在 fire 时仍匹配旧 pending。展示结果留下。重新打开后 pending 在写回完成后加回；卡面可先于 pending 显示。

## Risks / Trade-offs

- [关闭集合 Redis 抖动时，先前关闭的根可能短暂进入 pending 并叫醒] → 用户已选择全开且不卡流程；下次成功读到关闭集合后写回会再滤掉。打警告日志便于追查。
- [旧 App 若假定快照已删关闭根] → 现网 Flutter 已按本机开关置灰；发布顺序先 Go 后 Flutter，旧端多出来的快照项仍会被本机开关挡住。
- [Hub 总览会看到关闭根学习结果] → 运维可见全量结果，符合保留学习结果。
- [未归档的 `hub-predict-pro-fail-reason`] → 本变更实施后，归档该 Hub 变更时不得把「关闭集合读不到」重新写成写回失败。

## Migration Plan

1. 部署 Go voice/history：展示保留关闭根，pending/LA 过滤，读失败全开。
2. 部署 Flutter：快照可含关闭根，重新打开立刻显示。
3. 同步 Python 规格；推理代码若已含关闭根则不必为开关改模型。
4. 回滚：三仓一起回到「写回前从展示和 pending 去掉关闭根，读失败则写回失败」。

## Open Questions

无。关闭集合读失败默认全开；展示保留结果；推送与 Live Activity 过滤关闭根。
