# Tasks

## 1. 树模型与特征

- [x] 1.1 将三头估计器改为 `HistGradientBoostingRegressor` 的 `fit`/`predict`，去掉 `partial_fit` 与 `SGDRegressor`。用代码路径核对时刻、用时、用量头都走新估计器，镜像依赖仍只有 sklearn
- [x] 1.2 去掉夜间维构造与 20:00–6:00 判断，并把混合回看从 8 条改为 `FEATURE_TAPE=32` 条历史事实槽；保留当前时刻与各叶最近已完成用量/用时钉扎。用一段含 19:13 长睡、随后多于 8 条白天记录的历史构造特征，核对昨夜长睡的钟点与用时仍在当次向量中，且向量里没有夜间打标槽
- [x] 1.3 时刻头继续只出口自己给出的未来 `nextAt`，不因用时或用量变大而人工改晚。用代码路径核对推理出口没有“长觉必推迟/吃多必推迟”或亲和补点分支

## 2. CUD 当次重建

- [x] 2.1 `create`/`update`/`delete` 以及补记都按当时 ML 窗最近最多 1000 条非预约重建后再推理；`mutation=none` 仍只推理。用一次新增路径核对不再调用逐条增量，返回的预测来自重建后模型
- [x] 2.2 将 `MODEL_VERSION` 升为 9，特征长度写入模型。用一份 version 8 文件核对：加载后不当成可推理模型，满 30 条的 train/infer/deliver 会按当前 ML 窗重建并写出 version 9
- [x] 2.3 只读 status 把 version 8 报成未完成/`legacy_model`。用一次 status 查询核对不写盘、不把旧文件报成 `trained=true`

## 3. Pro 按根出口

- [x] 3.1 学习与推理改为按叶子（无子根按根自己），不再用 `mergePredict` 并桶。用代码路径核对 Pro 训推不再读取 `mergePredict` 来决定学习桶
- [x] 3.2 推理后按根汇总：无子根用自己的未来 `nextAt`；有子根取最早胜出子的 `nextAt`，写入根 `eventId`、`leafEventId`、该子 `lastStart` 与 expect。用喂养根下配方奶早于母乳的推理结果核对 JSON 只有喂养根一条，且 `nextAt` 等于配方奶自己的时刻
- [x] 3.3 进行中 `activeEtas` 对原先合并根下的用时叶也可给出正 `expectEndAt`。用母乳计时中的推理结果核对 `leafEventId` 与正结束时刻
- [x] 3.4 `speak_predict` 问根时匹配根 `eventId`，问子时匹配该根条目的 `leafEventId`。用分别指向喂养根与配方奶的问句路径核对都能命中同一条 Pro pending

## 4. 兄弟仓写回与展示

- [x] 4.1 Go 写回按根保存 Python JSON 的 `nextAt`、`leafEventId` 与 expect，不再因 `mergePredict` 剥 expect；pending 与 1 小时裁定按根。用原先合并喂养根的写回结果核对展示仍含 expect 与胜出子
- [x] 4.2 Flutter Pro 覆盖层直接使用快照根条目的 `nextAt`、`leafEventId` 与 expect，不再为 Pro 卡面在客户端挑选最近子桶。用营养品/喂养 Pro 卡核对展示的是该根胜出子，且基础轨仍可按 `mergePredict` 工作

## 5. 规格对齐与上线范围

- [x] 5.1 实现阶段把本变更 delta 合入 `openspec/specs/prediction/spec.md`、`protocol-contracts/spec.md`、`runtime-platform/spec.md`（或归档时合并）。核对主规格写明树模型、CUD 当次重建、去掉夜间维、Pro 按根给出胜出子、version 8 须重建
- [x] 5.2 列出需发版进程：先 `python-prediction` 与 Go 写回，再 Flutter Pro 页。核对 Dockerfile 仍不引入 torch

## Workflow follow-up

- 用户要求归档时再归档本变更。
- 归档时合并本 delta；若实现阶段已写妥主规格，可 `--skip-specs` 后删除本 change 目录。默认不保留 `openspec/changes/archive/`。
- 部署后需对已开通 Pro 的宝宝触发一次 infer 或 deliver，或等待下一次历史变动，旧 version 8 文件才会重建。
- 本仓 apply 先完成 Python 与 talk 问答；Go / Flutter 任务需在对应兄弟仓落地后再做联调。
