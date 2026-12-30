# Design

## Context

见 `proposal.md` 的 Why。`infer_device` 现在对 `create` / `rebuild` 一律 `_rebuild`：读 ML 窗、`fit_online_model`、落盘，再推理。满窗按叶分头后本地拟合大约二十秒。`mutation=none` 已经是「只重算特征、用当前模型」。快照 `GET` 先回旧展示，再异步 `mutation=none`。Go 写回对未过点超过 1 小时的旧猜整卡留旧，连 expect 一起留。`retrain-done` 接口还在，但是空实现。`trainedAt` 已写在宝宝 `meta.json`。

约束：CUD 先推理；24 小时用 `trainedAt`；维数变化同步重建；手动刷新每次重训；二次写回与刷新写回突破 1 小时留旧；不升 `MODEL_VERSION`；不编写测试文件。兄弟仓 Go 与本仓一起改。

## Goals / Non-Goals

**Goals:**

- CUD 当次只取窗、算特征、用当前模型推理并返回。
- 满 24 小时的 CUD 在返回后异步重训，训完回调 Go 二次写回。
- 手动刷新异步重训后再写回；这两类写回都换新 `nextAt` 与 expect。
- 无当前模型、旧版本、维数不符时，仍当次同步重建。

**Non-Goals:**

- 不改估计器、特征公式、30 条门槛、unix 秒闸、按叶出口形状。
- 不把 24 小时改成自然日，也不做无人值守的定时重训。
- 不改关推演、ensure、切轨、语音 infer 的只推理语义。
- 不改 Flutter 字段，不编写测试文件。

## Decisions

### 1. CUD 与刷新拆开：前者只推理，后者当次重训

deliver 继续收 history 的 `create` / `update` / `delete`。当前模型可用且维数一致时，这三条都只取窗推理。快照刷新改送 `mutation=rebuild`，Python 先近窗 `fit` 再推理。关推演、ensure、切轨仍 `none`。

备选：刷新继续 `none`。否决，用户要求手动刷新每次重训。  
备选：CUD 仍当次重建。否决，这正是要拿掉的慢路径。

### 2. 24 小时看 `trainedAt`，CUD 返回后再训

`now - trainedAt >= 86400` 且本次是 CUD、模型刚被用于推理时，启动该宝宝单飞后台重训。未满 24 小时的 CUD 不训。刷新重训成功会更新 `trainedAt`，随后 24 小时内的 CUD 不再因超时重训。

备选：按东八区自然日。否决，用户选定 24 小时。  
备选：CUD 当次同步等到重训结束。否决，当次仍会慢二十秒。

### 3. 二次写回走既有 `retrain-done`，并突破 1 小时留旧

异步重训成功后，prediction `POST` voice `/voice/internal/api/predict/pro/retrain-done`。Go 再 deliver `mutation=none` 取新模型 JSON，写回时视为强制换猜：即使旧 `nextAt` 未过点超过 1 小时，也改用本次 Python 的 `nextAt` 与 expect。刷新 `rebuild` 写回同样强制换猜。普通 CUD 第一次写回仍套 1 小时，只是真记下的那一叶按现规则立刻作废旧猜。

备选：二次写回仍套 1 小时。否决，训完卡面数字几乎不会变。  
备选：Python 自己写 Pro 键。否决，写回权仍在 Go。

### 4. 维数、版本、无模型仍同步重建

`_load_online` 与维数核对失败时，模型视为不可用。无论 mutation 是 CUD、刷新还是 `none`，满 30 条都当次重建。这与现网维数闸一致，只是 CUD 在维数一致时不再重建。

备选：维数不符时截断或补零继续推。否决，旧权重对不上新向量。

### 5. 不升 MODEL_VERSION

样本、头布局与特征公式不变，只改何时 fit。旧文件只要仍是当前版本且维数一致，CUD 可继续用。

## Risks / Trade-offs

- [刷新每次重训，下拉后更新中会持续到 fit 结束] → GET 仍先回旧展示；异步写回完成后再 SSE。接受刷新变慢，换 CUD 变快。
- [异步重训占用单 worker CPU] → 按宝宝单飞；CUD 第一次推理先返回。fit 在后台线程，发布仍原子替换。
- [重训期间又来 CUD] → 第一次写回用当时已发布模型；重训结束以训完时的窗为准，再二次写回。
- [二次写回强制换猜，卡面 `nextAt` 可能跳动] → 这是用户要的「训完立刻用新模型」；漏记点仍只在超过 1 小时换猜时追加，强制换猜不清空已有漏记，除非该叶真记下。
- [Go Train 客户端超时 30 秒] → 刷新与二次写回走 deliver 120 秒，不走 Train。
- [主规格仍有按根胜出与 version 8 文案] → 本 delta 按现网按叶写回写 1 小时例外；归档时与未归档 change 对齐，不在本变更归档。

## Migration Plan

1. 先发 `python-prediction`：CUD 只推理，刷新识别 `rebuild` 并重训，满 24 小时异步重训并回调。
2. 再发 Go voice：快照改送 `rebuild`，接回 `retrain-done`，刷新与二次写回强制换猜。
3. 回滚：两服务一起回退；模型文件无需因本变更重建。
4. 部署后无需为旧权重专门重建；下一次维数或版本闸、手动刷新或满 24 小时 CUD 会重训。

## Open Questions

无。刷新每次重训、二次写回突破 1 小时留旧、24 小时、维数同步重建，均已选定。
