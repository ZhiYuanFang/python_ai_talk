# Proposal

## Why

预测 Pro 已有对人开通壳，但开通后业务仍走 Flutter 本地亲和轨，`python-prediction` 仍是健康检查骨架。开通 Pro 的账号需要一条与基础轨业务解耦的服务端机器学习轨；未选用 Pro 的账号（含已开通但未显式切换者）必须继续用基础轨。两轨只共享宝宝历史事实。

## What Changes

- `python-prediction` 交付按宝宝落盘的轻量机器学习：训练、推理。训练与推理都只围绕该宝宝最近 30 条非预约历史；经既有 history 列表接口拉取（优先 `GET /device/history/api/v2/list` 的 `page`+`pageSize` 分页，MUST NOT 依赖 filter 的 500 条上限，也 MUST NOT 用单次 `limit` 当全量源），再按事件目录去掉预约。
- 首训、以及开通所用门槛，要求最近非预约历史不少于 30 条。开通且历史足够时立即按当时最近 30 条首训；之后历史 CUD 立即用当前模型按当时最近 30 条推理并回写 Pro 待办。距上次成功训练又新增满 30 条非预约时同时启动后台静默重训，重训不得阻塞该次推理或日常记录；重训成功后等下一次推理再用新模型，不因重训完成立刻重写 Pro 待办。
- 推理结果由 **Go 权威写入** Pro 轨 imminent / active-eta；本仓不直写 Redis。CUD 后旧 Pro 待办由 Go 立刻作废；推理失败 MUST NOT 用基础结果回填。Pro 计算失败不得影响基础轨问答所读的基础待办。
- `python-ai-talk` 预测问答在带 `wxId` 时把该参数传给 Go；Go 按该 wx **已存选用轨**（并复核 Pro 仍有效）返回基础或 Pro 数据。talk MUST NOT 仅因该 wx 持有 Pro 权益就当作 Pro 轨。预约事件仍走既有约定接口，不进间隔模型。
- 镜像允许 sklearn 类轻量依赖与宝宝模型卷；仍禁止把 talk 的 torch / chromadb 打进 prediction 镜像。
- **BREAKING（相对骨架规格）**：结束「骨架期不含预测模型业务 API」。

跨仓同名变更：`go_ai_talk` / `flutter_ai_talk` 的 `predict-pro-ml-rail`。

## Capabilities

### New Capabilities

（无。Pro 机器学习与问答选轨归入既有 `prediction`。）

### Modified Capabilities

- `prediction`：结束骨架禁模型 API；增加按宝宝、围绕最近 30 条非预约的训练/推理与 Pro 告警结构输出；每新增 30 条静默重训；语音预测按 wx 已存选用读 Go，且不把基础轨结果当作 Pro 播报。
- `runtime-platform`：prediction 镜像可装 sklearn 轻量栈；模型卷；Go / talk / prediction 可配置并调用 `PYTHON_PREDICTION_URL` 与 history 基址。
- `protocol-contracts`：内部 HTTP 契约补齐 prediction 训练/推理字段、最近 30 条非预约样本窗口，以及 Go 内部 imminent/active-eta GET 的可选 `wxId`（按已存选用选轨）。

## Impact

- `prediction/`：训练、推理、模型落盘、健康检查保留。
- `app/feeding/graphs/nodes/speak_predict.py`、`app/shared/http_client.py`：传 `wxId`，由 Go 按已存选用返回格子。
- `Dockerfile.python-prediction`、Compose volume、`.env` 中 `PYTHON_PREDICTION_URL` 与 history 基址。
- 依赖兄弟仓 Go：选用轨、权益复核、按轨 Redis/去重/限流、Pro 写入、历史拉取；Flutter 只消费 Pro 快照与告警，不在本仓实现。
