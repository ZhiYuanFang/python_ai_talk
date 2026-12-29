# Tasks

## 1. 更换在线估计器

- [x] 1.1 将 `prediction/trainer.py` 的间隔、用时、用量三头从 `MLPRegressor` 换成 `SGDRegressor.partial_fit`，间隔与用时按小时学习、推理再乘回秒。用一次满 30 条混合史首训后推理核对：各桶 `nextAt` 不再一律是上次发生后 60 秒，非合并睡眠 `expectDurationSec` 不是个位数秒，配方奶 `expectAmount` 不是个位数
- [x] 1.2 新增一条非预约后仍只对该估计器做增量学习并立即推理。用一次 create infer 核对 `learned=true`，且返回的 `nextAt` 来自更新后的模型，而不是固定加一分钟
- [x] 1.3 去掉 `infer_online` 里把不足 60 秒正间隔改写成 60 秒的地板；非正间隔仍省略该桶。核对推理代码不再出现把间隔抬成 60 的分支

## 2. 作废旧 MLP 模型

- [x] 2.1 将 `MODEL_VERSION` 升为 4，且仅当前版本视为可用在线模型。用一份 version 3 模型文件核对：加载后不当成可推理模型，满 30 条的 train/infer 会按近 100 条重建并写出 version 4
- [x] 2.2 只读 status 把 version 3 MLP 报成未完成/`legacy_model`，中文说明改为尚未换成当前在线模型。用一次 status 查询核对不写盘、不把旧文件报成 `trained=true`

## 3. 规格对齐与部署清单

- [x] 3.1 实现阶段把本变更 delta 合入 `openspec/specs/prediction/spec.md` 与 `openspec/specs/protocol-contracts/spec.md`（或归档时合并）。核对主规格写明稳定在线估计器、`nextAt`/expect 须回到历史量级、version 3 旧模型须重建，以及禁止 60 秒地板
- [x] 3.2 列出本仓需重部署进程：仅 `python-prediction`。核对 talk / Hub / Flutter 无需因字段形状发版

## Workflow follow-up

- 先归档已完成的 `predict-pro-ml-rail`、`predict-pro-bucket-ml`、`predict-voice-wxid`、`predict-pro-online-ml`、`predict-ml-ops-status`、`remove-predict-legacy-retrain`、`predict-pro-python-authority`，再归档本变更。
- 归档时合并本 delta；若实现阶段已写妥主规格，可 `--skip-specs` 后删除本 change 目录。默认不保留 `openspec/changes/archive/`。
- 部署后需对已开通 Pro 的宝宝触发一次 infer 或 deliver，或等待下一次历史变动，旧 version 3 文件才会重建。
