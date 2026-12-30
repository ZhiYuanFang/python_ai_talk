# Design

## Context

见 `proposal.md` 的 Why。`prediction/trainer.py` 现在用一份 `duration` 头、一份 `amount` 头拟合整宝宝。`_collect_record` 把 `hist + [row]` 送进 `build_features`，查询锚是该条 `start`，本条用量、用时会出现在 tape 与钉扎槽里。推理 `_attach_expect` / `predict_leaf_duration` 仍读这两份共用头。线上 `KHUTSN` 的 version 10 模型 `durationN=249`，等于 142 条睡眠加 107 条母乳；睡眠用时出口 209 秒，母乳 205 秒。特征侧已经钉住跨叶最近量，睡眠推理能看见配方奶用量和母乳用时。

约束：分头但仍看混合特征；时刻头继续一宝宝一份；不改出口字段；不编写测试文件。主规格里仍有更早的 version 文案，当前代码 `MODEL_VERSION` 已是 10。仍未归档的前序 change 不在本变更里归档。

## Goals / Non-Goals

**Goals:**

- 用量、用时按叶分头，标签尺度不再跨叶混用。
- 各叶头继续吃同一套混合特征，交叉用量、用时仍可见。
- 用量、用时样本不再把本条标签写进特征。
- version 10 文件作废后按近窗重建。

**Non-Goals:**

- 不拆时刻头，不改发生后查询点样本。
- 不改 `FEATURE_TAPE`、30 条门槛、unix 秒闸、expect 整数用量。
- 不改 Go / Flutter / talk 字段与卡面。
- 不把叶子历史裁成单叶窗口。
- 不编写测试文件。

## Decisions

### 1. 分头只拆标签，不拆特征

模型改为 `durationByLeaf`、`amountByLeaf`：键为叶子 `eventId` 字符串，值为现有头结构。收集样本时按该条叶子把 `(x, y)` 放进对应列表。`x` 仍由 `build_features(混合历史, catalog, leaf_id, query_at)` 生成，钉扎槽继续对所有叶子可见。

备选：继续共用一头，只修泄漏。否决，用户已选定分头；共用头仍把小时和分钟放进同一个 y。  
备选：每叶只看自己的历史。否决，与跨事件影响和现有钉扎规格冲突。

### 2. 用量、用时样本用开始前历史

处理一条记录时，用量、用时特征改为 `build_features(history_before, catalog, leaf_id, start)`，不含当前行。这样本条用量、用时不会进入 tape 或钉扎，训练题变成“开始前已知什么，这次会用多久/多少”。时刻头样本仍按现有发生后查询点，处理完当前行再收集。

备选：保留当前行但把本条用量、用时清零。否决，当前行身份仍可能让模型抄近旁其它槽；开始前历史与“这次尚未结束”一致。

### 3. 推理按叶取头，缺头就省略 expect

`_attach_expect` 与进行中 ETA 的 `predict_leaf_duration` 按 `leaf_id` 取该叶用时头或用量头。该叶头未拟合则不挂 expect，也不回落到其它叶或旧的共用头。时刻仍走共用 `nextAt` 头。

备选：缺头时用该叶历史中位数。否决，规格禁止用中位数补模型给不出的 expect。

### 4. 运维计数改为各叶头样本之和

`durationUpdates` / `amountUpdates` 继续对 status 暴露整数，值为各叶对应头 `n` 之和。不新增对外字段。`is_online_model` 除 version 外，还要求存在按叶头字典；旧的单头 `duration` / `amount` 结构即使 version 被误写成 11 也不可推理。

### 5. 模型版本升到 11

`MODEL_VERSION = 11`。version 10 及更早在 train/infer/deliver 路径重建；只读 status 的 `trained` 为假。特征维公式不变，但头布局变了，不能复用旧权重。

## Risks / Trade-offs

- [某叶样本少，分头后更难拟合] → 不足 2 条省略 expect，不借其它叶的头；30 条门槛仍按宝宝合计。
- [分头后单叶样本变少，树更深不稳] → 继续沿用现有小样本 `min_samples_leaf` 规则，按该叶样本数而不是全窗条数。
- [只改 Python、未重建旧文件] → version 闸强制重建；部署后需对已开通宝宝走一次 infer/deliver。
- [主规格 version 文案落后于代码] → 本 delta 按当前盘上 version 10 作废；归档时再与未归档前序 change 的主规格对齐。

## Migration Plan

1. 先发 `python-prediction`，`MODEL_VERSION` 升到 11。
2. 已开通 Pro 的宝宝在下一次 train、infer 或 deliver 时重建。
3. 回滚：回退 prediction 镜像后，version 11 文件会被旧进程视为不可用并按旧代码重建；无需改 Redis 字段。

## Open Questions

无。用量与用时都按叶分头，时刻头保持共用，已在方案里定下来。
