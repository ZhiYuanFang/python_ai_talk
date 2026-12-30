# Proposal

## Why

当前 Pro 预测仍用线性在线头，并靠夜间打标、近 8 条混合回看和 `mergePredict` 决定出口形状。线性头学不动昼夜节律；傍晚猜今夜入睡时，夜里 19 点开始的长睡进不了夜间槽，近 8 条又只剩白天记录。用户要把规则从机器学习里拿掉：只喂非预约历史，让模型自己判断昼夜与时量；Pro 出口改成每个根一条，对应它最近要发生的子事件，和 Flutter 预测页一致。

## What Changes

- 按宝宝模型改用 sklearn 树模型（`HistGradientBoostingRegressor`）。系统 MUST NOT 再要求 `partial_fit`。时刻头、用时头、用量头仍共用同一套特征；镜像继续只用 sklearn，MUST NOT 引入 torch。
- 新增、改删、补记后，系统 MUST 先按当时 ML 窗最近最多 1000 条混合非预约重建，再用重建后的模型推理并返回本次 Pro 结果。只读推理（`mutation=none`）MUST 仍只推理，不因开关或刷新重建。
- 学习与推理 MUST 继续只用非预约历史，MUST NOT 按 20:00–6:00 打夜间标，MUST NOT 再把混合回看截成 8 条，MUST NOT 用亲和、漏记追赶或“长觉必推迟”等规则改写模型输出。查询时刻与事件自身钟点、用量、用时仍作为历史事实进入特征，由模型自己选用。
- 当次特征 MUST 仍让各用量、用时事件最近一次已完成量对所有查询叶子可见。系统 MUST NOT 再规定必须保留夜间维槽。
- **BREAKING（Pro 出口）**：Python 预测 JSON、Go 写回后的展示与 pending MUST 按根给出：每个有把握的非预约根至多一条。无子的根预测该根自己。有子的根 MUST 选出最近要发生的胜出子，根条目的 `nextAt` MUST 等于该子自己给出的预测时刻，并 MUST 标出该子。胜出子若有用量或用时把握，根条目 MUST 带上该子的 expect。Pro 路径 MUST NOT 再按 `mergePredict` 决定出口。
- **BREAKING（模型文件）**：估计器、特征与出口桶变化后，`MODEL_VERSION` 升到 9。盘上 version 8 及更早文件视为 legacy，满 30 条后的下一次 train/infer/deliver 按当前 ML 窗重建。
- 基础轨与目录里的 `mergePredict` MAY 继续给 Flutter 基础预测使用。本变更不改 30 条门槛、unix 秒闸、1 小时留旧的时长，也不改预约根走约定时刻。

## Capabilities

### New Capabilities

（无。树模型自学、CUD 先重训、Pro 按根胜出子出口，仍归入既有 `prediction`。）

### Modified Capabilities

- `prediction`：树模型与 CUD 当次重建；去掉夜间打标与近 8 条回看；Pro 忽略 `mergePredict`，每个根用胜出子自己的 `nextAt` 与身份出口；version 8 作废。
- `protocol-contracts`：新增通知也走当次重建；成功 JSON 按根条目给出，并在有子时带胜出子标识。
- `runtime-platform`：prediction 镜像继续允许 sklearn 树模型；读目录时用亲子与预约标志做根出口，Pro 路径不再依赖 `mergePredict`。

## Impact

- `prediction/trainer.py`、`prediction/settings.py`、`prediction/catalog.py`、`prediction/service.py`：树模型、特征去掉夜间维与 8 条回看、按叶子学习、按根汇总胜出子、升版本。
- `prediction` 只读 status：version 8 及更早报未完成。
- 兄弟仓 Go 写回：按根消费 Python JSON，合并根不再剥掉 expect，pending 与展示对齐根条目。
- 兄弟仓 Flutter Pro 页：直接使用根条目的 `nextAt`、胜出子与 expect，不再为 Pro 卡面在客户端挑选最近子桶。
- 需重部署：`python-prediction`；随后需发版 Go 写回与 Flutter Pro 展示。基础轨 `mergePredict` 可保留。
- 与进行中的 `predict-robust-online-next-at`、`predict-ml-unix-second-next-at` 衔接：unix 秒闸保留；本变更替换线性增量头与 Pro 桶出口。
- 不编写测试文件。
