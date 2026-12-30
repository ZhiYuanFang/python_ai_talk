# Tasks

## 1. 稳住在线头

- [x] 1.1 将 `prediction/trainer.py` 三头的 `SGDRegressor` loss 改为 `huber`，继续逐条 `partial_fit`，时刻/用时仍按小时学习。用一段含常规小时间隔、并夹一条跨数十天间隔的混合史做首训后推理，核对：至少一桶给出 unix 秒 `nextAt`，喂养或睡眠类桶的时刻与其已观察间隔同一量级，且不再出现比 `lastStart` 多数个数量级的时刻
- [x] 1.2 新增一条非预约后仍只对该估计器做增量学习并立即推理。用一次 create 路径核对 `learned=true`，返回的 `nextAt` 仍为 unix 秒，而不是空的非预约列表
- [x] 1.3 推理出口继续省略无法还原为晚于当前时刻之 unix 秒的桶。核对该路径没有用中位数、亲和、默认间隔或截断爆炸值补 `nextAt`

## 2. 作废 version 6 并重建

- [x] 2.1 将 `MODEL_VERSION` 升为 7，仅当前版本视为可用在线模型。用一份 version 6 文件核对：加载后不当成可推理模型，满 30 条的 train/infer/deliver 会按当前 ML 窗重建并写出 version 7，随后给出 unix 秒 `nextAt`
- [x] 2.2 只读 status 把 version 6 报成未完成/`legacy_model`。用一次 status 查询核对不写盘、不把旧文件报成 `trained=true`
- [x] 2.3 若 `service.py` 或其它加载路径仍把 version 6 当成当前模型，改为走现有 legacy 重建。用代码路径核对 infer/deliver 不会拿 version 6 权重直接出 `nextAt`

## 3. 规格对齐与上线核对

- [x] 3.1 实现阶段把本变更 delta 合入 `openspec/specs/prediction/spec.md` 与 `openspec/specs/protocol-contracts/spec.md`（或归档时合并）。核对主规格写明混合尺度下仍须给出历史量级时刻、version 6 须重建、重建后成功响应须重新带上 unix 秒机器学习 `nextAt`
- [x] 3.2 列出本仓需重部署进程：仅 `python-prediction`。核对 Go / Hub / Flutter 无需因字段形状发版
- [ ] 3.3 部署后对有效 Pro 宝宝触发一次 infer 或 deliver，再 ensure 或刷新快照。核对展示里机器学习 `nextAt` 与 `lastStart`、预约项同为 unix 秒，且喂养或睡眠类桶重新出现

## Workflow follow-up

- 用户要求归档时再归档本变更。
- 归档时合并本 delta；若实现阶段已写妥主规格，可 `--skip-specs` 后删除本 change 目录。默认不保留 `openspec/changes/archive/`。
- 进行中的 `predict-ml-unix-second-next-at` 仍负责单位与闸门；本变更上线并完成 3.3 后，该变更的展示刷新核对才具备机器学习 unix 秒时刻可看。
- 部署后需对已开通 Pro 的宝宝触发一次 infer 或 deliver，或等待下一次历史变动，旧 version 6 文件才会重建。
