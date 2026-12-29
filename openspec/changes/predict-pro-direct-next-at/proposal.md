# Proposal

## Why

当前 Pro 时刻是「上次发生 + 模型猜的间隔」，过点后会一直停在旧 `nextAt`。产品要模型直接猜下一次完整时刻；过点后先超时 1 小时，再改猜再下一次。超时宽限是展示规则，不宜再绑在 Python 写键上。所有 Pro 数字键应改由 Go 统一裁定并写回，刷新、CUD、关推演、开通与切轨走同一套逻辑。

## What Changes

- 模型直接学习并输出下一次完整 `nextAt`（unix 秒，与历史 `startTime` 同格式）。内部用相对当前/上次的编码，出口再还原成秒。MUST NOT 再以间隔推算 `nextAt`。用量、用时仍直接猜。推理 MUST 看见当前时刻。`MODEL_VERSION` 升到 5，version 4 及更早的间隔头作废并重建。
- Python 只负责学习，以及按当前时刻给出「后面还会发生什么」的预测 JSON。1 小时超时不进模型。
- **BREAKING（内部契约）**：Pro pending / alerts / activeEtas / 展示快照改由 Go 权威写入并 PUBLISH。Python `deliver`/`infer` MUST NOT 再写这些键。Go 在刷新、history CUD、关/开推演、ensure、切到 Pro 时：先让 Python 学习或推理，再按上一份展示做 1 小时裁定，过滤关闭根、合并预约，写回 Redis，投 `rail=pro` 延时叫醒，Refresh Live Activity，并 PUBLISH `app:predict:pro:notify`。
- 刷新 Pro 快照时，Go MUST 先返回 Redis 旧展示，再异步重算；裁定完成后经 SSE 更新前端。没人打开 App 时，满 1 小时 MUST NOT 主动重算。
- 1 小时规则只套 `nextAt`：`now - 旧 nextAt > 3600` 才换新或省略；正好满 1 小时仍留旧猜。该桶刚被真记下后旧猜立刻作废。预约不套滚动。`activeEtas.expectEndAt` 不套该规则。
- 连漏不封顶。展示保留最近 3 次错过的猜点。改猜之后，非合并用量与用时仍继续显示。预警跟着 Go 裁定后的展示走。
- 兄弟仓 `go_ai_talk` / `flutter_ai_talk` 同步契约、写键权威与卡面。

本仓假设：漏记点由 Go 在裁定换猜时追加旧 `nextAt`，最多保留最近 3 个；真记下后清空该桶漏记点。Python 推理只输出仍晚于当前时刻的 `nextAt`。关闭集合仍按宝宝存在 Redis，由 Go 写回前读取。

## Capabilities

### New Capabilities

（无。）

### Modified Capabilities

- `prediction`：时刻改为直接猜完整 `nextAt`；Python 不再权威写 Pro 键；覆盖、量级、旧模型作废与告警条款去掉间隔推算。
- `protocol-contracts`：infer/deliver 改为返回 JSON 不写键；Go 写回、1 小时裁定、刷新先回缓存；CUD 失败仍不得用基础轨回填。
- `runtime-platform`：`python-prediction` 不再承担 Pro 数字写键与 PUBLISH；Go 写回仍依赖同网 Redis 与 prediction URL。

## Impact

- 本仓 `prediction/`：时刻头与相对编码；特征含当前时刻；version 5 作废间隔头；infer/deliver 只返回 JSON；去掉 Python 写 Pro Redis、投递延时与 PUBLISH。
- 兄弟仓 `go_ai_talk`：统一 Pro 写回；刷新先读展示再异步裁定；CUD / 关推演 / ensure / 切轨均写回；合并预约、关推演过滤、漏记点、叫醒、LA、PUBLISH。
- 兄弟仓 `flutter_ai_talk`：展示漏记点；未超时也显示用量；卡上显示用时；SSE 仍吃裁定后的展示帧。
- Redis：Pro 数字键改由 Go 写；展示事件可带最近 3 个漏记 unix 秒。叫醒仍按 pending 匹配。
- 发布顺序：先 Go 写回与 prediction JSON，再 Flutter 展示，最后不再依赖 Python 写键。
