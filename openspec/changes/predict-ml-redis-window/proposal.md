# Proposal

## Why

Pro 在线学习每次首训、复训和推理都经 `v2/list` 打 history MySQL；App 日常翻页也不走现有 `history:record:list`，而该键 TTL 只有 60 秒，Redis 几乎起不到加速。Python 若自建历史副本，重部署会丢。需要把机器学习取史改到按宝宝封顶的专用 Redis 窗，并让 App 翻页真正走全量 list 缓存。

## What Changes

- 新增 Pro/ML 专用 Redis 窗：按宝宝存去掉预约后、按发生时刻最近最多 1000 条非预约。无 TTL。单宝宝条数封顶。该宝宝已无任何有效 Pro 绑定时 MUST 立刻删窗。宝宝号迁移 MUST 删除旧号窗。
- 开通 ensure、切到 Pro 且需要训推时，Go MUST 预热该窗后再异步通知 Python。预热与训推 MUST NOT 阻塞开通、切轨或 history CRUD 的前端返回。
- `python-prediction` 首训、U/D 复训、推理特征、只读门槛计数 MUST 从该窗读取，MUST NOT 再为这些路径翻页拉取 `GET /device/history/api/v2/list`。MUST NOT 在 Python 侧持久化历史副本。
- 首训与改删/补记重建的样本上限从近 100 条改为近 1000 条非预约。满 30 条门槛不变。新增仍逐条增量学习。
- **BREAKING（内部契约）**：history 新增非预约后，Go 通知 deliver 时 MUST 带上该条学习所需字段。Python 用该条增量学习，推理特征仍可读 ML 窗。
- 修改或删除后，Go MUST 先维护 ML 窗，再异步通知 Python 用窗内近 1000 条复训。复训路径 MUST NOT 因本次 U/D 再打一遍 history 分页库。窗 miss 时 Go MAY 回源 MySQL 重建一次。
- 既有 `history:record:list:{deviceNo}` TTL 从 60 秒改为 6 小时。App/后台的 v1/v2 历史翻页 MUST 优先读该全量 list（含预约），命中后在服务端切页返回；miss 时回源 MySQL 并回填。HTTP 响应形状与排序保持不变。
- 预测结果仍写既有 Pro Redis 键并 PUBLISH `app:predict:pro:notify`；Go 继续转 SSE。prediction MUST NOT 对 App 提供 SSE。
- 兄弟仓 `go_ai_talk` 负责窗的预热、CUD 维护、到期删窗、list TTL、翻页读缓存，以及 deliver 载荷扩展。本仓实现 Python 读窗与学习上限。

本仓假设：事件目录仍走既有 HTTP `event/options`；filter/piece 不在本次改翻页缓存；ensure 与切 Pro 都要预热 ML 窗；窗按 `startTime` 取近 1000 条非预约。

## Capabilities

### New Capabilities

（无。ML 窗、翻页读缓存与取史路径仍归入既有 `prediction` 与 `protocol-contracts`。）

### Modified Capabilities

- `prediction`：首训/重建改为近 1000 条；训推与只读门槛改从 ML Redis 窗取史；新增用通知中的记录增量学习；U/D 用窗复训；Python 不落历史副本。
- `protocol-contracts`：deliver 在新增时须能携带该条历史字段；约定 ML 窗键语义与 list 缓存 6 小时、翻页走 Redis 的对外分页契约不变。

## Impact

- 本仓 `prediction/`：样本窗口、history 读取、deliver 入参、status 计数、去掉训推路径上的 `v2/list` 翻页。
- 兄弟仓 `go_ai_talk`：history 缓存 TTL 与 v1/v2 翻页、ML 窗维护、Pro 到期删窗、deliver 通知载荷、ensure/switch 预热。
- Redis：新增按宝宝 ML 窗键；全量 list 存活时间变长。
- 需重部署：`python-prediction` 与随后升级的 Go history/voice。App 翻页 URL 与字段不变。
- 不改估计器、今日桶出口、亲和禁令、Hub SSE 字段形状。
