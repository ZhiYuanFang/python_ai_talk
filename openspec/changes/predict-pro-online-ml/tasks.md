# Tasks

## 1. 混合样本与拉史窗口

- [x] 1.1 在 `prediction/samples.py` 与 `prediction/history_client.py` 改为按发生时刻收集混合非预约记录，去掉预约，MUST NOT 再按预测桶截 30 条。用一次目录+列表核对：睡眠/配方奶/母乳出现在同一学习序列，预约不进入
- [x] 1.2 门槛「非预约合计 ≥ 30」从新到旧翻页，凑满 30 条即可停；首训与重建从新到旧最多取 100 条非预约后按时间正序。核对不足 30 条不首训，满 30 条但不足 100 条仍用已有条数首训
- [x] 1.3 新增路径按 meta 的 `lastLearnedHistoryId` 只拉未见记录并按时间正序学习，MUST NOT 因超过 100 条拒绝新增学习。核对待学 id 之后的新记录被吸收，且本次没有把全量史拉完

## 2. 在线模型与首训增量

- [x] 2.1 用 sklearn `MLPRegressor.partial_fit` 实现按 `deviceNo` 隔离的在线模型（version 3），混合特征含用量/用时，间隔与 expect 分头。确认镜像仍只有 sklearn/numpy/joblib 级依赖，未引入 torch。用一次满 30 条首训核对模型文件写出且 `partial_fit` 可调用
- [x] 2.2 `mutation=create`（或兼容 `createdNonAppointment=true`）时对未见非预约逐条增量学习，学完立即用新模型推理。核对本次 `nextAt` 来自更新后模型，且不再等满 30 条后台重训
- [x] 2.3 磁盘上 version 小于 3 的按桶模型视为未就绪，满 30 条时按近 100 条混合历史首训。核对加载旧 joblib 后不会继续用按桶 HistGradientBoosting 推理

## 3. 改删重建与 Pro 出口

- [x] 3.1 `mutation=rebuild` 或补记（未见记录发生时刻早于已学最后一条）时，按近 100 条非预约重建并原子替换，再用新模型推理。核对修改用量或删除记录后，旧模型不再作为本次最终预测
- [x] 3.2 推理出口仍按今日桶：合并根只出根级 `nextAt` 且不挂 expect；非合并有把握时带 expect；`activeEtas` 与 `alerts` 仍返回。核对合并喂养学习仍能读到叶子量，出口无 expect 字段
- [x] 3.3 推理路径去掉亲和回落与生日半衰期补 expect。无模型或合计不足时 `ready=false` 且空列表。核对无模型响应不含亲和 `nextAt`，某桶给不出正时刻则省略该桶

## 4. 契约、talk 与主规格

- [x] 4.1 `POST /v1/internal/infer` 接受 `mutation=create|rebuild|none`；`none` 只推理不 `partial_fit`。核对三种请求分别走增量、重建、只读；本服务仍不写 Redis
- [x] 4.2 核对 `speak_predict` 仍只按 `wxId` 读 Go；选用 Pro 且格子为空时不改读基础轨，近 7 日兜底不得称为 Pro 预测
- [x] 4.3 若主规格仍写骨架禁模型 API 或按桶/亲和口径，实现阶段把 `openspec/specs/prediction/spec.md`、`protocol-contracts`、`runtime-platform` 改写成在线学习要求。核对主规格不再要求 30 条按桶窗口或亲和回落
- [x] 4.4 列出本仓需重部署进程：`python-prediction` 与（若 talk 有改）`python-ai-talk`；兄弟仓 `go_ai_talk` 须随后传 `mutation`

## Workflow follow-up

- 先归档已完成的 `predict-pro-ml-rail`、`predict-pro-bucket-ml`、`predict-voice-wxid`，再归档本变更。
- 归档时合并本 delta；若实现阶段已写妥主规格，可 `--skip-specs` 后删除本 change 目录。默认不保留 `openspec/changes/archive/`。
- 本仓需重部署：`python-prediction`；Go 须能区分新增与改删后再依赖改删重建。
