# Design

## Context

见 `proposal.md`。规格已要求出口 `nextAt` 为与历史 `startTime` 相同的 unix 秒，但 `prediction/samples.py` 只把字段收成 `int`，没有像 talk `_parse_epoch` 那样把 `> 1e12` 折成秒。`trainer.infer_online` 用 `query_at + offset` 拼时刻，只校验正值和晚于现在。Go 写回只要求 `NextAt > 0`；1 小时留旧比较的是 `now - oldNextAt <= 3600`，旧值若是 16 位数，这个差为负，坏点会被一直留下。现网 `khutsn` 展示里预约 `nextAt` 与 `lastStart` 已是 10 位 unix 秒，机器学习 `nextAt` 不是。

## Goals / Non-Goals

**Goals:**

- 训推时刻先归一成 unix 秒，再算特征、标签和间隔。
- 出口时间点与 `lastStart`、预约 `nextAt` 同为 unix 秒量级。
- 已污染的模型按当前 ML 窗重建；status 不把坏模型报完成。
- Go 写回拒收非 unix 秒 `nextAt`，并立即作废展示里的这种旧猜。

**Non-Goals:**

- 不要求卡面显示到秒。
- 不改内部按小时缩放的学习尺度。
- 不把特征钟点从小时改成分钟或秒。
- 不回落亲和、中位数或基础轨补 `nextAt`。
- 不编写测试文件。

## Decisions

1. **时刻归一放在 prediction 读入边界**  
   `_start_time` / `_end_time` 与 deliver 新增行在进入学习前统一：`> 1e12` 视为毫秒并整除 1000；结果须落在与 `time.time()` 相同的 unix 秒量级（实现可用 `1e9 <= t < 1e12` 这类与当前纪元匹配的窗口，今日即 10 位秒）。无法归一的行不参与该条标签。  
   备选：只在出口把 `nextAt` 除以 1000。否决，输入若已混单位，间隔和权重已经学歪，出口除法救不回。  
   备选：假定历史永远是秒、不做归一。否决，talk 查史已经按毫秒兼容，prediction 继续裸 `int` 会把同一份史读成两种单位。

2. **出口做 unix 秒量级闸，不合法就省略该桶**  
   `nextAt`/`lastStart`/`startAt`/`expectEndAt` 必须与当前 unix 秒同量级；`medianSec`/`expectDurationSec` 必须是秒级时长，不能到时刻量级。不合法 `nextAt` 省略该桶，不补中位数。  
   备选：把爆炸值截断到某个上限。否决，截断会伪造时刻。

3. **坏模型当不可用并当次重建，不强制升 MODEL_VERSION**  
   加载后若 `lastStartTime` 或任一 `bucketGaps` 不是秒级量级，视为与 legacy 同类：满 30 条则当次重建。status 只读，报未完成。健康的当前版本模型继续用。  
   备选：一律升到 version 7 全量作废。否决，这次要修的是量级污染，不是特征维变化；没坏的模型不必陪绑重建。若实现时发现归一化改变了已存 gap 语义，再升版本。

4. **Go 在 1 小时表之前先判 unix 秒量级**  
   旧 `nextAt` 或 Python 新 `nextAt` 若不是与 `time.Now().Unix()` 同量级，分别视为无旧猜 / 该桶未给出。旧坏点立即丢掉，不写入 `missedTips`。合法新值直接用新。  
   备选：只改 Python，等旧点自然超过 1 小时。否决，坏点的 `now - oldNextAt` 为负，永远超不过 1 小时。

5. **发布必须带一次写回**  
   部署 prediction 与 Go 后，对有效 Pro 宝宝 ensure 或刷新快照，让重建后的 unix 秒 `nextAt` 写进展示。无人刷新时仍不因墙钟主动重算，这与既有刷新条款一致。

## Risks / Trade-offs

- [现网窗内 `startTime` 已是秒，爆炸来自模型权重而非输入] → 出口闸 + 坏间隔重建仍能挡住并换掉污染模型；归一化防止再次学歪。  
- [毫秒折秒误伤合法的远未来秒] → 今日 unix 秒远小于 `1e12`；折秒后仍须落在秒级窗口。  
- [重建窗口内 Pro 短暂未就绪] → 与既有满 30 条当次重建相同；status 显示未完成。  
- [Go 先上、Python 未重建] → 写回会丢掉坏点，展示可能暂时缺桶，直到 Python 给出 unix 秒新值。故先 prediction 再 Go。  
- [status 把坏模型报未完成，但文件仍在] → 只读不删盘，与旧版模型相同。

## Migration Plan

1. 部署 `python-prediction`：时刻归一、出口量级闸、坏模型当次重建。  
2. 部署 Go：写回校验 unix 秒，非秒级旧猜立即作废。  
3. 对有效 Pro 宝宝触发 ensure 或快照刷新，确认展示机器学习 `nextAt` 与 `lastStart` 同为 10 位 unix 秒。  
4. 回滚：两仓一起回到不校验量级的版本；已重建模型仍可被旧代码加载，坏展示需再写回一次。

## Open Questions

无。单位回到 unix 秒；毫秒按 talk 查史同样折秒；坏旧猜不套 1 小时；不升特征版本。
