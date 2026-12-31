# Design

## Context

见 `proposal.md` 的 Why。现网 Python 在删掉晚间补记后，已按回退后的窗口给出今晚的睡眠 `nextAt` 与更早的 `lastStart`。Go `newOccurrence` 只在 `lastStart` 变大时换猜；`adjudicatePredictProItem` 在 `now - 旧 nextAt <= 3600` 时整项返回旧条目。旧猜若仍在未来，这个差值是负数，条件一直成立，所以删除后卡面继续停在次日凌晨，连 `lastStart` 和用时一起留下。

用时头在 `_collect_record` 里用该条 `start` 做查询锚；`_attach_expect` 却把时刻头用的当前 `query_at` 传给用时头。线上把查询锚拨到预测夜睡开始时刻后，同一套权重能给出十余小时量级；用下午当前时刻则落到约一小时小睡。

约束：两处一起改；不升 `MODEL_VERSION`；不改估计器；不编写测试文件。兄弟仓 Go 与本仓一起改。主规格 1 小时裁定仍写按根，现网已按叶裁定；本 delta 按现网语义补上回退作废。仍未归档的 `predict-cud-infer-async-retrain` 不在本变更归档。

## Goals / Non-Goals

**Goals:**

- `lastStart` 回退时立刻换猜，展示不再钉住已删或已改早的最近一次发生。
- 下一次用时与训练一样，按该次开始钟点取特征。
- `lastStart` 未变时，普通 CUD 仍留旧；真记下、刷新重训、二次写回的现规则保持。

**Non-Goals:**

- 不改时刻头、用量头查询锚、进行中 ETA 查询锚。
- 不处理 `lastStart` 未变、只删了更早记录的留旧。
- 不重训、不升版本，不把“补记晚间睡眠后猜到次日凌晨”当成估计器缺陷来改。
- 不改 Flutter 字段，不编写测试文件。

## Decisions

### 1. 用 lastStart 变小识别历史回退，而不是只看 mutation=delete

写回比较同一叶旧展示与本次 Python 的 `lastStart`。本次值更小，就强制采用本次 `nextAt` 与 expect，且不把旧猜写入 `missedTips`。删除最近一次、把最近一次开始时刻改早，都会让 `lastStart` 回退；只判断 `mutation=delete` 会漏掉改早。

备选：凡是 `update`/`delete` 都突破留旧。否决，会把未改该叶最近发生的普通改删也提前换猜，和现网 CUD 留旧冲突。  
备选：回退也记漏记点。否决，旧猜对应的是已撤销事实，不是到点未记。

### 2. 真记下、刷新、二次写回、未变 lastStart 的留旧保持原序

裁定顺序：无效秒值作废 → `lastStart` 变大视为真记下 → `lastStart` 变小视为回退 → 刷新或二次写回强制换猜 → 其余仍看 1 小时。旧展示缺 `lastStart` 时，不走回退分支，避免把缺字段误判成回退。

备选：回退时若 Python 省略该叶就清空。采纳：回退表示旧事实已不成立，Python 给不出未来时刻时 MUST 省略该叶，不得留旧。

### 3. 下一次用时在已知 nextAt 后再取特征

`_predict_leaf_item` 仍先用当前时刻跑时刻头，得到 `nextAt`。`_attach_expect` 对 duration 再 `build_features(..., nextAt)`，用该叶用时头预测。用量仍用当前时刻，避免本变更同时改用量口径。`predict_leaf_duration` 继续服务进行中 ETA，调用方仍传入当前时刻。

备选：时刻和用时都改用预测开始时刻。否决，时刻头训练样本是发生后的当前查询点，推理必须继续用现在。  
备选：用时也改训练查询锚为样本收集时的墙钟。否决，标签是“这次开始后会睡多久”，应对齐开始钟点。  
备选：进行中 ETA 改用 `startAt`。本变更不做，避免和“尚未结束的剩余时长”搅在一起。

### 4. 不升模型版本

特征维、头结构、训练样本都不变，只改推理查询锚和写回裁定。盘上 version 11 可继续用。部署后下一次 infer/deliver 就会给出新用时；已冻在展示里的旧用时，要等回退换猜、刷新或二次写回才会换掉。

## Risks / Trade-offs

- [只发 Python、不发 Go] → 删除后 JSON 已对，卡面仍留旧；发版清单必须同时包含 voice。
- [只发 Go、不发 Python] → 删除后能换时刻，用时仍可能是下午小睡量级。
- [预测 nextAt 的钟点与真实下次开始有偏差] → 用时跟着预测开始时段走，这与“先猜何时、再猜这次多久”一致。
- [`lastStart` 未变的删旧记录仍留旧] → 明确不在本范围；需要立刻换数时仍可靠手动刷新。
- [主规格与未归档 change 文案不一致] → 本 delta 按现网按叶裁定和 CUD 留旧来改；归档时再与前序 change 对齐。

## Migration Plan

1. 先发 `python-prediction`，再发 Go voice。
2. 对已冻住的宝宝做一次会让该叶 `lastStart` 回退的写回，或做一次手动刷新，清掉旧展示。
3. 回滚时两进程一起回到上一版；已写回的新猜可留在 Redis，下次旧规则写回会再按 1 小时留旧。

## Open Questions

无。用量查询锚、进行中 ETA、补记后的时刻头输出，都已明确留到后续变更。
