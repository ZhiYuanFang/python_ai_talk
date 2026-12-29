# Design

## Context

见 `proposal.md`。当前 `infer_online` 用间隔头得到秒数，再 `nextAt = lastStart + interval`。`deliver` 由 Python 写 Pro Redis 并 PUBLISH。Go 快照 GET 只读展示键。history CUD、关推演、ensure、切轨都只通知 Python `deliver`。Flutter 卡上用量仅超时显示，用时不显示；Pro 覆盖后通常没有漏记点。

## Goals / Non-Goals

**Goals:**

- 时刻头直接给出完整 `nextAt`，出口为 unix 秒。
- Go 统一写回 Pro 数字键，并执行 1 小时展示裁定。
- 刷新先回旧展示，写回后再 PUBLISH/SSE。

**Non-Goals:**

- 不把 1 小时规则做进模型。
- 不在无人刷新时按墙钟主动重算。
- 不让 `activeEtas` 套 1 小时换猜。
- 不改基础轨亲和与基础轨漏记追赶。
- 不把关闭根移出学习样本。
- 不编写测试文件。

## Decisions

1. **时刻标签用相对查询时刻的偏移，出口还原 unix 秒**  
   训练时，该桶再次发生后，以上一次发生时刻为查询锚，标签为「下一次真实 `startTime` − 查询锚」，按小时缩放后 `partial_fit`。推理时查询锚为当前时刻，特征加入当前小时、星期，以及该桶距上次发生的已过时长。出口 `nextAt = 查询锚 + 还原秒`；若不晚于当前时刻则省略该桶。  
   备选：直接回归 unix 秒。否决，SGD 对 `1e9` 量级不稳。  
   备选：继续学间隔再加成。否决，与直接猜时刻冲突。

2. **Python 只出原料 JSON**  
   保留 `/v1/internal/infer` 与 `/deliver`。二者都可学习，但成功只返回 JSON。原料 `events` 只含 `nextAt > now` 的桶，可带 `lastStart`、expect。关闭根过滤、预约合并、1 小时裁定、写键、延时 MQ、LA、PUBLISH 全部改到 Go。  
   备选：Python 仍写原料 Redis 再由 Go 过滤。否决，旧展示会被提前覆盖，1 小时比较失去上一份。

3. **Go 按桶裁定 `nextAt`**  
   比较式：`now - oldNextAt > 3600` 才算超过 1 小时。正好 3600 秒仍留旧。  
   - 刷新 / 关推演 / ensure / 切轨：套 1 小时表。  
   - CUD：若该桶最新真实 `startTime` 已新于上一份展示所依据的发生，立即作废旧猜，不套 1 小时；其他未发生新记录的超时桶仍套表。  
   - 预约：合并约定 `nextAt`，过点也不滚。  
   - `activeEtas`：采用本次 Python 结果，不拿旧 `expectEndAt` 做 1 小时保留。  
   备选：整表要么全旧要么全新。否决，各桶进度不同。

4. **漏记点**  
   仅当裁定用新 `nextAt` 替换旧猜时，把旧 `nextAt` 追加进该桶 `missedTips`，只留最近 3 个。留旧猜时原样保留。该桶真记下后清空。字段只进展示快照，不进 pending 叫醒匹配键。Flutter Pro 覆盖把 `missedTips` 铺到卡上，文案沿用现有「可能漏记」。

5. **刷新路径**  
   `GET /device/api/predict/pro/snapshot` 仍立即返回展示键。返回后异步走统一写回。同一 `deviceNo` 写回单飞；进行中又来一次则记脏，结束后用更新世代再跑，避免旧推理覆盖新 CUD。GET 本身不把展示标失败。

6. **统一写回入口**  
   history CUD、forecast-off、ensure、切到 Pro，都改为 Go 取 Python JSON 后写回。HTTP 仍立即返回。CUD 仍先作废 Pro pending，再异步写回。写回成功后由 Go 投 `rail=pro` 延时消息、Refresh LA、PUBLISH。带正 `wxId` 时由 Go 做 after-write，不再让 Python 回调。

7. **预警跟裁定后的展示**  
   Go 用写回后的 `nextAt` 与该桶 `lastStart`、近期间隔中位计算 `long_gap`/`short_gap`。Python 可不作为预警权威。继续禁止 `overdue`。

8. **Flutter 展示**  
   Pro 卡在有 expect 时显示用量与用时，不再要求超时才显示用量，也不再隐藏用时。漏记点有则显示。超时 1 小时内仍按 `nextAt < now` 显示已超时。

9. **模型版本 5**  
   `MODEL_VERSION=5`。version 4 间隔头视为 legacy，满 30 条后的下一次 train/infer/deliver 重建。status 对 version 4 报未完成。

10. **发布顺序**  
    先上 Go 写回与 Python 只返回 JSON，再上 Flutter 展示。Python 旧镜像若仍写键，会与 Go 抢写，不能单独先发 Flutter。

## Risks / Trade-offs

- [查询锚训练用上次发生、推理用 now，分布不一致] → 特征加入已过时长与当前钟点，让模型看见「已经过多久」。若上线后时刻明显漂移，再补「发生后若干查询点」样本，不回到间隔头。  
- [无人刷新时锁屏继续显示旧超时点] → 产品已接受；打开 App 刷新后才换猜。  
- [刷新与 CUD 并发] → 按宝宝单飞加世代，后完成的旧任务丢弃。  
- [Python 旧进程仍写 Pro 键] → 发布时先停 Python 写键，Go 成为唯一写者。  
- [相对编码还原后略抖] → 出口仍校验必须晚于 now，否则走「Python 未给出该桶」的 1 小时表。

## Migration Plan

1. 部署 prediction：version 5、infer/deliver 不写键。  
2. 部署 Go：统一写回、刷新异步裁定、PUBLISH。  
3. 部署 Flutter：漏记点、用量/用时展示。  
4. 对有效 Pro 宝宝触发一次 ensure 或刷新，确认 version 4 文件被重建。  
5. 回滚：三仓一起回到 Python 写键与间隔头；version 5 文件在旧代码中应视为不可用并重建。

## Open Questions

无。漏记点留最近 3 次；ensure 与切轨归 Go 写回；内部相对编码、出口 unix 秒。
