# Proposal

## Why

Pro 在线学习已经按宝宝逐条更新，但当前 `MLPRegressor.partial_fit` 每次只对单条样本走一步，间隔/用时标签又直接用秒，三个头都停在个位数。推理再把过小正间隔抬成 60 秒后，Hub 上看到的 `nextAt` 变成上次发生后整一分钟，非合并 expect 的用时/用量也是个位数，看起来没有机器学习效果。需要换成更稳的在线估计器，让 `nextAt` 与 expect 回到与该宝宝历史同一量级。

## What Changes

- 把按宝宝在线学习的间隔头、用时头、用量头从 `MLPRegressor` 换成支持 `partial_fit` 的更稳在线估计器；混合特征、今日桶出口、首训 30 条、近 100 条首训/重建、新增逐条学习均保持。
- 模型版本升高。盘上现有 version 3 MLP 文件视为旧模型，下次满门槛的 train/infer/deliver MUST 重建，MUST NOT 继续用旧权重给出预测。
- 推理 MUST 直接使用模型给出的正间隔计算 `nextAt`。MUST NOT 再把不足 60 秒的正间隔改写成 60 秒。给不出可用正间隔时省略该桶，MUST NOT 伪造时刻。
- 非合并 expect 的用时、用量 MUST 来自更新后的对应头，并与该宝宝已观察用时/用量同一量级；MUST NOT 再输出个位数秒或个位数用量这类未学会的占位。
- 只读 status 的「可用在线模型」改为新版本；旧 MLP 文件按旧模型处理，运维中文说明仍须能区分尚未换成当前在线模型。
- 不改 Go/Hub/Flutter 的 `nextAt`/expect 字段形状，不回落亲和或基础轨。

**BREAKING**：已发布的 version 3 模型文件不再视为可推理的在线模型；部署后须按近窗重建，否则 status 为未完成、Pro 推理未就绪。

## Capabilities

### New Capabilities

（无。更换在线估计器与纠正出口尺度仍归入既有 `prediction` 与 `protocol-contracts`。）

### Modified Capabilities

- `prediction`：在线估计器改为更稳的增量模型；旧 version 3 MLP 作废并重建；`nextAt` 与 expect 必须回到历史量级，禁止 60 秒地板伪造时刻。
- `protocol-contracts`：infer/deliver 成功给出的 `nextAt` 与非合并 expect 必须是模型学到的间隔与用量/用时，不得再是上次发生后固定 60 秒或个位数占位。

## Impact

- `prediction/trainer.py`、`prediction/settings.py`、`prediction/service.py`：换估计器、升模型版本、去掉 60 秒地板、旧 MLP 当 legacy。
- 盘上 `model.joblib`：部署后旧文件需在下次学习/推理路径重建。
- 需重部署：`python-prediction`。talk / Hub / Flutter 无需因字段形状发版；展示数字会随新模型变化。
- 镜像仍只用 sklearn/numpy/joblib，不引入 torch。
