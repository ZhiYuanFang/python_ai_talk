# Tasks

## 1. 按桶样本与机器学习

- [x] 1.1 在 `prediction/history_client.py` 与 `prediction/samples.py` 按事件目录 `mergePredict`/`parentId`/`eventType`/`isAppointment` 划分预测桶；每桶按发生时刻截最近至多 30 条非预约。用一次内部拉取核对：合并根子记录并入根桶，非合并叶子分桶，某桶超过 30 条只留最新 30 条，预约不进桶
- [x] 1.2 非合并 `time`/`number` 桶在有效训练行达到 4 条时分别拟合用量或用时与间隔模型，推理 `nextAt` 须结合用量/用时特征；合并根只出根级 `nextAt` 且不挂 expect。用一次达标样本推理核对该字段
- [x] 1.3 开通与首训仍要求宝宝非预约合计不少于 30 条；单桶不足 30 条但达到 ML 下限仍用已有样本。核对不足合计拒绝首训，单桶 12 条达标时可推理该桶

## 2. 亲和回落与推理出口

- [x] 2.1 在 `prediction/` 自写对齐当前 Flutter `event_next_predictor.dart` 的亲和回落（钟点亲和、月龄半衰期、直方图护栏、非合并 expect、合并根不挂 expect、漏记追赶）；回落样本必须是该桶最近至多 30 条，MUST NOT 改走近 7 日或 talk 的 `predict_algo.py`。某桶未达 ML 下限但亲和能算出时，核对推理 `nextAt`/expect 来自该回落
- [x] 2.2 亲和回落读既有 birthday 接口计算半衰期；目录缺 `mergePredict` 时不得只按 history `eventId` 忽略合并配置。核对日志可见目录亲子关系参与分桶
- [x] 2.3 推理成功响应带桶级 `eventId`/`nextAt`/`title`/可选 `parentEventName` 与有把握的 expect*，并含 `activeEtas`（非合并进行中有把握时正 `expectEndAt`）和既有 `alerts`。用一次非合并睡眠计时中的推理核对字段；本服务仍不写 Redis

## 3. 重训编排与 talk 消费

- [x] 3.1 CUD 后立即按各桶当时最近至多 30 条推理；满 30 条新增仍后台静默重训且不阻塞该次推理。核对未满 30 条新增也立即返回新结果
- [x] 3.2 选用 Pro 时，`speak_predict` 的用量/用时/`expectEndAt` 只读 Go 返回的 Pro 格子；Pro 格子无数时不得改读基础轨，也不得把近 7 日结果说成 Pro。用一次 Pro 空 expect 的用时问答核对未播报基础时长

## 4. 部署核对

- [x] 4.1 列出本仓需重部署进程：`python-prediction` 与 `python-ai-talk`；prediction 镜像仍不得引入 torch

## Workflow follow-up

- 先归档三仓已完成的 `predict-pro-ml-rail`，再归档本变更。
- 归档时将主规格中 ml-rail 的混合 30 条训推/契约标题改写为按桶窗口；若实现阶段已写妥主规格，可 `--skip-specs` 后删除本 change 目录。
- 本仓需重部署：`python-prediction`、`python-ai-talk`。
