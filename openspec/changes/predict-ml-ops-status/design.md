# Design

## Context

见 `proposal.md`。当前 `GET /v1/internal/status` 只读盘上 `model.joblib` 与 `meta.json`，返回 `trained`、`reason`（`no_model` / `legacy_model` / `unreadable_model` / 空）、`trainedAt`、`version`。它不拉历史，所以不足 30 条也会报 `no_model`。Go Hub 把未完成原因原样拼进「机器学习：未完成（reason）」。train/infer 失败只打日志，不落盘。门槛计数已有「凑满 30 即停」；在线模型头上已有 `n`、`lastHistoryId`、`lastStartTime`，meta 已有 `trainedAt` 与 `lastLearnedHistoryId`。

## Goals / Non-Goals

**Goals:**
- 扩展既有 status，一次只读给出门槛进度、学习健康、机器码与中文运维说明。
- 失败原因只根据本次查询看到的盘、模型与历史计算。
- 保持 `trained` 兼容；Hub 升级前仍能判断完成态。

**Non-Goals:**
- 不持久化上次 train/infer 异常，不做失败历史列表。
- 不改学习、推理、亲和或 Redis。
- 本仓不改 `history.html`；兄弟仓跟进总览字段与中文展示。
- 不报宝宝全量非预约总数，满 30 即停。

## Decisions

1. **仍用同一只读 status 接口**  
   继续 `GET /v1/internal/status?deviceNo=`，避免 Hub 再开一条探活。备选新增 `/internal/ops-status` 会让 Go 双查；否决。

2. **盘上模型与门槛计数分开判定**  
   先按现有只读路径判断 `trained` / 旧模型 / 损坏。再单独拉历史计非预约，凑满 30 即停。`trained` 只表示 version 3 模型可用，不因当前条数回落改成未完成。备选「条数不足则一律未完成」会把仍可用的模型说成没学过；否决。

3. **进度字段可区分未知与 0**  
   建议字段：`sampleCount`、`sampleGate`（30）、`sampleKnown`（bool）、`sampleReady`（已知且 ≥ 30）。拉史或目录失败时 `sampleKnown=false`，`sampleCount` 置 0 仅作占位，调用方 MUST 先看 `sampleKnown`。备选省略 `sampleCount`；显式 `sampleKnown` 更不容易把缺字段当成 0 条。

4. **健康数字从已加载模型与只读 meta 读取**  
   已完成时：`intervalUpdates` / `durationUpdates` / `amountUpdates` 取三头 `n`；`lastLearnedHistoryId` / `lastLearnedStartTime` 优先模型，缺则 meta；`trainedAt` 仍取 meta。未完成时这些数为 0。不另建进度库。

5. **当下原因优先级**  
   查询当下按此顺序给出 `reason` 与中文 `message`：  
   - 模型无法读取 → `unreadable_model`，「模型文件无法读取」  
   - 旧版按桶模型 → `legacy_model`，「盘上仍是旧版按桶模型，尚未换成在线模型」  
   - 进度未知且无可用模型 → 保留盘上未完成码，`message` 说明门槛进度暂时查不到  
   - 未完成且已知条数 < 30 → `insufficient_samples`，「非预约历史不足 30 条，当前 N 条，还差 M 条」  
   - 未完成且已满 30 → `no_model`，「样本已满门槛，但还没有可用在线模型」  
   - 已完成且已知条数 < 30 → `trained=true`，`reason` 可空，`message` 点明门槛已回落、当前 N 条  
   - 已完成且进度未知 → `trained=true`，`message` 说明已有模型但门槛进度暂时查不到  
   - 已完成且门槛正常 → `reason` 空，`message` 为「当前无失败」或等价完成说明  
   拉史失败时 HTTP 仍 200，避免 Hub 把「进度未知」误标成整段不可达。缺 `deviceNo` 仍 400。

6. **不写上次失败**  
   status、train、infer 都不把异常写入 meta。本次正常就返回当下正常。备选把 lastError 写入 meta 能看到历史，但用户明确只要当下；否决。

7. **中文文案由 prediction 生成**  
   `message` 用简体中文，给运维看。Go 透传，Hub 优先展示 `message`，不再把 `no_model` 直接拼进页面。机器码留给兼容与排障。

8. **status 仍只读、可不抢写锁**  
   模型发布是原子替换，status 不写盘，故不取学习锁，以免挡住 CUD 推理。读到刚替换前后的短暂不一致可接受。拉史只走既有 list 分页与事件目录，MUST NOT 传 `limit`。

## Risks / Trade-offs

- [status 开始依赖 history] → 超时与失败只让进度未知，不把已判定的模型态改成 502。  
- [旧 Hub 仍展示机器码] → 本仓先发 prediction；`go_ai_talk` 随后透传 `message` 与进度。升级前完成态仍靠 `trained`。  
- [满 30 后停计] → 运维看到 30/30，看不到 84 条；符合门槛进度而非全量统计。  
- [不记历史失败] → 偶发 infer 超时刷新后可能看不到；运维看当下模型与门槛，排障仍靠 prediction 日志。

## Migration Plan

1. 先发 `python-prediction`：旧 Go 忽略新字段，仍可用 `trained`。  
2. 再发 `go_ai_talk` voice-service 与 Hub 静态页，展示中文进度、健康与 `message`。  
3. 回滚 prediction 后新字段消失，Hub 应回退到完成/未完成/不可达，不得因缺字段整页失败。

## Open Questions

无。门槛进度与学习健康都要、失败只看当下、文案给运维中文，已由用户定稿。
