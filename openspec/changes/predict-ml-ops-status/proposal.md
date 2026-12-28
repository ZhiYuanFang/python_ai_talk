# Proposal

## Why

后台设备运维页已能看到宝宝机器学习「已完成 / 未完成 / 不可达」，但看不出门槛还差几条、学得怎样，失败时也常把 `no_model` 这类机器码直接甩给运维。不足 30 条目前还会被说成没有模型。需要按当下状态给出门槛进度、学习健康和中文失败原因，方便运维判断该等样本、该查历史，还是该查模型文件。

## What Changes

- `GET /v1/internal/status` 在既有 `trained` / `reason` / `trainedAt` / `version` 上扩展，按当下只读返回：门槛进度（当前非预约条数相对 30）、学习健康（间隔/用时/用量头更新次数、最后学到的历史 id 与时刻、最近成功学习时间）、以及给运维看的中文说明。
- 失败原因只描述**这一次查询时的当下状态**。MUST NOT 把上次 train/infer 的异常写入 meta 或另存历史错误日志供 status 回放。
- 门槛未满时，当下原因 MUST 是样本不足并带进度，MUST NOT 再笼统报成无模型。
- 拉历史失败时，MUST NOT 编造样本条数；当下原因 MUST 说明门槛进度暂时查不到。status HTTP 仍返回 200，以便总览能区分「模型态已知、进度未知」与整段不可达。
- 查询仍 MUST 不训练、不推理、不写盘、不创建模型目录。
- 既有 `trained` 语义保持：盘上有可用 version 3 在线模型即为已完成。即便当前非预约已掉到 30 条以下，只要模型仍可用，也 MUST 同时给出已完成与当前门槛数字。
- 机器码 `reason` 保留，供兼容；给运维看的文案 MUST 是中文 `message`（字段名以实现为准，语义必须是中文运维说明）。
- 兄弟仓 `go_ai_talk` 需把新字段透传到 `GET /voice/admin/api/predict/device-overview`，并把 Hub 卡片从机器码改成中文门槛进度、学习健康与当下原因。本仓不改 Hub 页面，也不改 Flutter / talk 播报。

本仓假设：门槛进度只需凑满 30 即停，已满显示 30/30，不必报宝宝全量非预约总数。学习健康数字从已加载的在线模型与只读 meta 读取，不另建进度库。

## Capabilities

### New Capabilities

（无。运维只读状态仍归入既有 `prediction` 与 `protocol-contracts`。）

### Modified Capabilities

- `prediction`：只读状态须返回门槛进度、学习健康与当下中文失败原因；查询不得训练或写盘。
- `protocol-contracts`：内部 status 响应须含进度、健康与中文说明字段，并保持 `trained` 兼容。

## Impact

- `prediction/`：`model_status`、只读模型加载、门槛计数、内部 status 路由。
- Go `StatusResult`、设备预测总览与 `history.html` 机器学习卡片（兄弟仓）。
- 不改 infer/train 学习路径，不持久化历史失败。
- 需重部署：`python-prediction`；Hub 展示依赖随后升级的 `go_ai_talk` voice-service。
