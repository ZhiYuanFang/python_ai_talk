# Tasks

## 1. 只读状态扩展进度与健康

- [x] 1.1 扩展 `model_status`：先只读判定盘上 `trained` / 旧模型 / 损坏，再拉历史计非预约并满 30 即停；返回 `sampleCount`、`sampleGate`、`sampleKnown`、`sampleReady`。用一次不足 30 条的只读查询核对进度为实际条数/30，且未创建模型目录
- [x] 1.2 已完成时从已加载模型与只读 meta 填入间隔/用时/用量更新次数、最后学到的历史 id 与时刻、`trainedAt`；未完成时这些数为 0。用一次已训宝宝查询核对健康数字可读，未训宝宝不表现为已学完
- [x] 1.3 拉史或目录失败时仍返回 HTTP 200，`sampleKnown=false`，不编造条数，并保留已判定的 `trained`。用一次断开 history 的查询核对不是 502，也不是把未知写成真实 0 条进度

## 2. 当下中文原因且不落盘历史失败

- [x] 2.1 按 design 优先级生成机器码 `reason` 与运维中文 `message`：未满 30 且无可用模型报样本不足并带还差条数；已满仍无模型、旧模型、损坏模型可区分。用不足 30 条、满 30 无模型、旧文件、坏文件各查一次，核对中文说明且不足门槛不再只报无模型
- [x] 2.2 已完成但当前非预约少于 30 时保持 `trained=true` 并在 `message` 点明门槛回落；已完成且进度未知时说明模型在、进度查不到；正常完成时 `message` 可与失败态区分。用这三类查询各核对一次
- [x] 2.3 status/train/infer 都不把上次异常写入 meta 或另存失败记录。核对一次失败后再做正常只读查询，原因只反映当下，不回放上次失败文案

## 3. 契约、规格与部署清单

- [x] 3.1 `GET /v1/internal/status` 继续校验内部密钥，旧字段 `trained`/`reason`/`trainedAt`/`version` 保持可解析。用无密钥请求核对拒绝；用只读旧字段的解析核对完成态判断仍可用
- [x] 3.2 若实现阶段主规格尚未写入本变更口径，把 `openspec/specs/prediction/spec.md` 与 `openspec/specs/protocol-contracts/spec.md` 补上只读运维状态、门槛进度、学习健康与当下中文原因。核对主规格能对上对应 Scenario
- [x] 3.3 列出本仓需重部署进程为 `python-prediction`；兄弟仓 `go_ai_talk` 须随后透传新字段并在 Hub 展示中文进度、健康与 `message`。核对清单不含本仓 Hub 页面改动

## Workflow follow-up

- 归档前先处理已完成的 `predict-pro-online-ml`、`predict-voice-wxid`、`predict-pro-bucket-ml`、`predict-pro-ml-rail`，再归档本变更。
- 归档时合并本 delta；若实现阶段已写妥主规格，可 `--skip-specs` 后删除本 change 目录。默认不保留 `openspec/changes/archive/`。
- 本仓需重部署：`python-prediction`。Hub 中文展示依赖随后升级的 `go_ai_talk` voice-service 与 `history.html`。
- `go_ai_talk` 侧建议另开变更：总览透传进度/健康/`message`，卡片不再把 `no_model` 直接给运维。
