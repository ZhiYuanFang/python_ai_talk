# Proposal

## Why

线上 Pro 睡眠用时被猜成约 3 分钟，而这台宝宝已结束睡眠多为数十分钟到数小时。当前一宝宝只有一个用时头、一个用量头，睡眠小时级标签和母乳分钟级标签挤在同一个回归器里；训练时又把本条自己的用量、用时写进特征。用户要求交叉影响继续可见：猜睡眠仍要看见母乳时长和喂奶量，猜喂养也要看见睡眠用时，因此不能把叶子历史拆开。本变更只把用量、用时改成按叶分头，特征仍用混合流水和跨叶钉扎。

## What Changes

- 用时头、用量头 MUST 按叶子分开拟合。睡眠用时样本只进入睡眠用时头，母乳用时样本只进入母乳用时头；配方奶用量样本只进入配方奶用量头，喝水用量样本只进入喝水用量头。时刻头仍是一宝宝一份，继续用混合历史。
- 各叶用量、用时头 MUST 仍使用与时刻头相同的混合特征向量：最近混合 tape、查询叶身份、当前时刻，以及各用量、用时事件最近一次已完成量。睡眠推理 MUST 仍能看见最近配方奶用量和母乳用时；配方奶推理 MUST 仍能看见最近睡眠用时。MUST NOT 改成该叶只看自己的历史。
- 用量、用时训练样本 MUST 用该条开始前已经完成的历史构造特征。MUST NOT 把本条自己的用量或用时写入当次 tape 或钉扎槽。进行中、尚无结束的用时仍 MUST NOT 当作已完成用时。
- 某叶用量或用时样本不足 2 条时，该叶对应头 MUST 视为未拟合，出口 MUST 省略该叶 expect。MUST NOT 借用其它叶子的用量或用时头来填格。
- 睡眠已观察用时多为数十分钟到数小时时，该叶用时出口 MUST 与这些已观察用时同一量级。MUST NOT 再给出接近母乳分钟级的睡眠用时。
- **BREAKING（模型文件）**：头结构从共用用量/用时头改为按叶分头，`MODEL_VERSION` 升到 11。盘上 version 10 及更早文件视为 legacy，满 30 条后的下一次 train/infer/deliver 按当前 ML 窗重建。只读 status MUST NOT 把 version 10 报成已完成。
- 出口 JSON 字段、unix 秒闸、Go 写回、Flutter 按根卡面、talk 按叶读缓存保持不变。本变更不改时刻头样本、不改 `FEATURE_TAPE`、不引入 torch。

## Capabilities

### New Capabilities

（无。按叶用量/用时头与混合特征仍归入既有 `prediction`。）

### Modified Capabilities

- `prediction`：用量、用时改为按叶分头，特征仍为混合历史与跨叶钉扎；训练样本不得泄漏本条标签；睡眠用时须回到已观察量级；version 10 作废并重建。

## Impact

- `prediction/trainer.py`、`prediction/settings.py`、`prediction/service.py`：按叶收集并拟合用量/用时头，推理按叶取头，status 汇总各叶头样本数，升模型版本。
- 盘上 `model.joblib`：部署后 version 10 文件需在下次学习/推理路径重建。
- 需重部署：`python-prediction`。Go / Hub / Flutter 字段无需因本变更发版。
- 仍未归档的 `predict-pro-leaf-cache-direct-next-at` 等 change 不代替本变更归档。
