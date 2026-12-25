# Tasks

## 1. prediction 训练推理

- [x] 1.1 在 `prediction/` 增加按 `deviceNo` 的最近 30 条非预约拉取、首训、推理与满 30 条新增后的后台静默重训；样本 MUST 经既有 `v2/list` 的 `page`+`pageSize` 拉取并按事件目录去掉预约；首训须不少于 30 条。用内部 HTTP 验证：有模型时 CUD 后立即按当时最近 30 条返回 `eventId`/`nextAt`（满 30 条新增也不等待重训），不足 30 条或无模型时返回未就绪且不编造时刻；重训成功后不立刻再推理；更早非预约与预约事件不进入该次训推样本
- [x] 1.2 推理响应产出可排序的结构化 `alerts`（`level`/`eventId`/`code`/`message`）；用一次多样本推理核对字段齐全
- [x] 1.3 为 train/infer 增加内部密钥校验，无密钥请求被拒绝；健康检查 `GET /v1/health` 仍 200

## 2. 镜像、卷与配置

- [x] 2.1 更新 `Dockerfile.python-prediction` 安装 sklearn 轻量依赖且不引入 torch/chromadb/sentence-transformers；本地 build 后健康检查可通过
- [x] 2.2 Compose / overlay 挂载宝宝模型卷并 gitignore 运行时模型目录；重建容器后既有模型文件仍在卷上
- [x] 2.3 在 `.env.example` 与基线 environment 文档化 `PYTHON_PREDICTION_URL`，以及 prediction 拉取 history 所需的同网基址

## 3. talk 选轨问答

- [x] 3.1 `http_client` 内部 imminent/active-eta GET 在有正 `wxId` 时附带该参数；无 `wxId` 时请求仅含 `deviceNo`
- [x] 3.2 `speak_predict` 把请求中的 `wxId` 传入上述 GET；对照日志确认问答请求带 `wxId`，且 MUST NOT 在 talk 内按 Pro 权益自行改轨
- [x] 3.3 预约事件问答仍走既有 appointment-next，MUST NOT 把 Pro 间隔结果当作预约 `nextAt`
- [x] 3.4 选用 Pro 且 Go 返回空待办时，talk 不得改拉基础轨填补；用一次空 Pro 键问答核对未播报基础 `nextAt`

## 4. 联调核对

- [x] 4.1 在 prediction 容器内对样例 `deviceNo` 走 train→infer，确认不写 Redis、最近 30 条以外的非预约记录与预约事件不进入间隔模型
- [x] 4.2 列出本仓需重部署进程：`python-prediction` 与 `python-ai-talk`

## Workflow follow-up

- 三仓 `predict-pro-ml-rail` 均实现并评审通过后，再分别 archive。
- 归档时将本仓 delta 合并进 `openspec/specs/prediction`、`runtime-platform`、`protocol-contracts` 后删除 change 目录。
