# Tasks

## 1. 删除后台重训主路径

- [x] 1.1 从 `prediction/service.py` 去掉 `createsSinceTrain` 累加、`_maybe_start_retrain`、`_run_background_retrain` 与 `_notify_retrain_done`。用一次已有模型的新增 infer 核对：日志只有增量学习，进程内不再出现后台重训线程或重训回调
- [x] 1.2 infer 成功与未就绪响应不再把 `retrainStarted` 当作可启动后台重训的信号；若保留该键则恒为未启动。用一次新增 infer 的 JSON 核对不会出现 `retrainStarted=true`
- [x] 1.3 `_rebuild` / `_persist` / meta 不再读写 `createsSinceTrain`。用一次同步重建后的 meta 核对不再写回该旧字段

## 2. 去掉仅服务于旧重训的落盘与配置

- [x] 2.1 从 `prediction/model_store.py` 删除重训单飞与 `model.joblib.retrain` 旁路；发布模型改为临时文件原子替换。用一次首训或增量学习核对当前模型可加载，目录里不再新写出 `.retrain` 旁路
- [x] 2.2 删除 prediction 侧仅用于重训回调的 `voice_service_url()` 读取；talk 的 voice 配置保持不动。核对 `prediction/` 不再引用 `VOICE_SERVICE_URL`，且 train/infer/status 仍只依赖 history 基址与内部密钥

## 3. 规格对齐与部署清单

- [x] 3.1 实现阶段把本变更 delta 合入 `openspec/specs/prediction/spec.md` 与 `openspec/specs/protocol-contracts/spec.md`（或归档时合并）。核对主规格写明新增后不得后台满额重训，且 infer 不再回调重训完成
- [x] 3.2 列出本仓需重部署进程：仅 `python-prediction`。核对 talk / Hub / Flutter 本变更无需发版

## Workflow follow-up

- 先归档已完成的 `predict-pro-ml-rail`、`predict-pro-bucket-ml`、`predict-voice-wxid`、`predict-pro-online-ml`、`predict-ml-ops-status`，再归档本变更。
- 归档时合并本 delta；若实现阶段已写妥主规格，可 `--skip-specs` 后删除本 change 目录。默认不保留 `openspec/changes/archive/`。
- 兄弟仓 `go_ai_talk` 的 `retrainStarted` / `retrain-done` 清理另开变更，不阻塞本仓删除。
