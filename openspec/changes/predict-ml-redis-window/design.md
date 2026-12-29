# Design

## Context

见 proposal.md。当前 prediction 经 `v2/list` 取史；Go `history:record:list` TTL 60 秒且 v1/v2 翻页不读它；deliver 只带 `deviceNo/mutation/createdNonAppointment/wxId`。模型文件已挂卷持久化。预测结果 Pro 键本身无 TTL，经 Redis PUBLISH 由 Go 转 SSE。

## Goals / Non-Goals

**Goals:**

- ML 取史走无 TTL、最多 1000 条非预约的专用窗。
- App v1/v2 翻页走 6 小时全量 list 缓存。
- CRUD 与开通/切轨不等待 Python 训推。
- Python 不落历史副本。

**Non-Goals:**

- 不改 filter、piece、latest 的既有 TTL 与路径。
- 不把事件目录改为 Redis 必读。
- 不改估计器、今日桶、亲和禁令、SSE 字段。
- 不把 Pro 预测结果写入 MySQL。

## Decisions

1. **两套 Redis，职责分开**  
   - ML 窗：建议键 `voice:predict:mlhistory:{deviceNo}`（全小写，与现有 cachekit 分段风格一致）。只存非预约、按 `startTime` 近 1000 条。无 TTL。  
   - 全量 list：继续用 `history:record:list:{deviceNo}`，含预约，TTL 改为 6 小时。  
   不复用全量 list 做 ML：App 要含预约，ML 不要预约；全量无上限，千条窗有上限。  
   备选：只把 list TTL 拉长给 Python 读。否决，因全量膨胀且分页/预约语义不同。

2. **Go 写窗，Python 只读**  
   预热、CUD 维护、到期删除都在 Go。Python GET 窗；miss 则失败/未就绪，不回源 `v2/list`。避免 Python 与 Go 双写同一窗。  
   备选：Python miss 时自己 HTTP 拉史。否决，回到打库。

3. **预热时机**  
   ensure、切到 Pro 且需要训推、以及有效 Pro 宝宝窗 miss 后的 CUD/复训前，由 Go 异步回源 MySQL 建窗，再 `NotifyDeliverAsync`。预热 MUST NOT 放在 CRUD HTTP 同步路径上阻塞返回。  
   普通用户翻页只回填全量 list，不建 ML 窗。

4. **CUD 维护**  
   - 非预约 C：全量 list 若存在则 patch；ML 窗若存在则按 `startTime` 插入并裁到 1000；deliver 携带该条字段。  
   - 预约 C：只维护全量 list；不学习。  
   - U/D：先改全量 list（若存在）和 ML 窗（若该宝宝仍有有效 Pro）；删除后若窗不足 1000 且库中还有更早非预约，回源补一条。然后异步通知 Python 复训。  
   - 窗 miss 且仍有有效 Pro：先重建窗再通知。  
   补记（新行时刻早于已学最后一条）仍升级为按窗重建。

5. **翻页读缓存**  
   `ListHistoryPage` / `ListHistoryPageV2`（及后台带 eventIds 的分页）先 `ListHistory` 同源的全量缓存；命中后内存过滤、按 `id` 倒序切片，`total` 用过滤后长度。miss 则查库灌全量再切页。响应契约不变。  
   备选：按 page 键缓存。否决，CUD 失效页键更碎。

6. **Python 样本上限**  
   `FIRST_TRAIN_WINDOW` 改为 1000。门槛仍 30。新增仍增量，不因超过 1000 停止学习。特征回看仍用窗内近条。事件目录继续 HTTP。status 计数读窗，满 30 可停。

7. **到期删窗，模型文件可留**  
   与「到期后模型文件可保留」并存：无有效 Pro 绑定即删 ML 窗；盘上模型可留待再开通。再开通须重新预热窗。

8. **通知通道不变**  
   仍 deliver → 写 Pro 键 → PUBLISH `app:predict:pro:notify` → Go SSE。不新增 Python SSE。

## Risks / Trade-offs

- [全量 list 6 小时占用随历史变长] → 仅热宝宝保留 6 小时；与千条 ML 窗分开。  
- [首次翻页 miss 要拉全量，比现在单页查询更重] → 换随后 6 小时翻页不再打库。  
- [CUD 时 list 或窗 miss] → list 可等下次翻页回源；有效 Pro 的 ML 窗必须重建后再通知 Python。  
- [deliver 旧客户端不带新增行] → 本变更为内部契约 BREAKING，Go 与 prediction 须一起发。  
- [Redis 整实例丢失] → 窗与预测键都会没；史以 MySQL 为准，下次预热/翻页回源，预测等下一次 deliver。  
- [兄弟仓未同步] → 本仓 Python 读窗会失败；发布顺序先 Go 建窗与改 deliver，再 prediction。

## Migration Plan

1. 先发布 Go：list TTL 6 小时、v1/v2 翻页读缓存、ML 窗维护与到期删除、deliver 增字段、ensure/switch 预热。  
2. 再发布 `python-prediction`：读窗、1000 条、新增用载荷。  
3. 回滚：prediction 回退到 `v2/list` 版本；Go 可恢复 list 60 秒与翻页打库，并停止写 ML 窗。已写入的无 TTL 窗可按键前缀删除。

## Open Questions

（无。窗内容、到期删窗、翻页走 Redis、list TTL 6 小时已在探索中确认。）
