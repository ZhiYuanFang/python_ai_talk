# Design

## Context

见 `proposal.md`。当前三头都是 `SGDRegressor(loss="squared_error")` 逐条 `partial_fit`，时刻/用时标签按小时。特征同时有 0–1 钟点维和按小时计的间隔、已过时长；现网 `khutsn` 窗里还有约 23 天的间隔。unix 秒闸已挡住 16 位 `nextAt`，但按当前窗重建后权重仍炸，infer `ready` 且机器学习 `events` 为空。`model_times_are_seconds` 只看 `lastStart` 与已存间隔，拦不住这种权重。version 6 文件间隔已是秒，infer 会继续加载。

本地用同一套 `fit_online_model` / `infer_online` 核对：当前 `squared_error` 在含或不含跨天长间隔时都会把时刻头训炸；只裁小时特征、改 `average=True` 或更小固定步长也救不回来。同一特征下把 loss 换成 `huber` 后，重建能给出 unix 秒 `nextAt`，间隔回到该桶小时或天的量级。

## Goals / Non-Goals

**Goals:**

- 首训、增量与重建后，时刻头在现有小时特征上给出可还原为 unix 秒的未来偏移。
- 用时头、用量头继续与时刻头共用同一估计器与特征。
- version 6 文件部署后作废，下次满门槛学习/推理重建；status 在重建前报未完成。

**Non-Goals:**

- 不改 unix 秒闸、Go 写回、1 小时裁定或 Flutter 字段。
- 不回落中位数、亲和或默认间隔，不截断爆炸值冒充时刻。
- 不增加 Hub 重训按钮，不改混合回看条数，不引入 torch。
- 不在本变更里做特征标准化或对数变换。

## Decisions

1. **三头继续用 `SGDRegressor.partial_fit`，loss 改为 `huber`**  
   规格要求逐条增量。`huber` 仍支持 `partial_fit`，对长间隔标签和混合尺度特征比 `squared_error` 稳。探索里它是唯一在现有 `fit_online_model` 路径上重新给出 unix 秒时刻的改动。备选：继续 `squared_error` 只升版本。否决，重建会再炸一次。备选：换成批量 Ridge。否决，新增路径必须逐条更新。备选：`PassiveAggressiveRegressor`。此前已因步长更敏感未采用，本变更不回头。

2. **保持小时标签与现有特征向量，先不标准化**  
   小时缩放已经在做。本地把 `huber` 再叠 `StandardScaler` 会把预测压得过小；只裁小时特征也挡不住 `squared_error` 爆炸。本变更只换损失，特征维不变。若上线后个别桶时刻仍漂，再另开变更处理尺度。

3. **模型版本升到 7**  
   version 6 的间隔和 `lastStart` 已是秒，不能靠现有 `unscaled_model` 触发重建。`MODEL_VERSION=7`，`is_online_model` 只接受 7。加载 version 6 时与 legacy 相同：满 30 条则当次重建。status 只读，`trained=false`，`legacy_model`。

4. **出口闸与省略规则不动**  
   重建后仍走现有 unix 秒与“必须晚于现在”校验。给不出合法未来时刻的桶继续省略，不补点。这样若新头仍偶发失败，会暴露为缺桶，而不是假时刻。

5. **Go / Hub / Flutter 不发版**  
   字段形状与写回契约不变。卡面恢复依赖 Python 重新给出 unix 秒机器学习 `nextAt`，再由既有 ensure 或快照刷新写回。

## Risks / Trade-offs

- [个别桶仍给不出未来时刻] → 按现规格省略该桶；验收看喂养/睡眠等常规桶是否回到 unix 秒，而不是要求每个稀有桶都出数。  
- [部署后短时间 Pro 未就绪] → 满 30 条的下一次 infer/deliver 当次重建；status 先显示 legacy。  
- [huber 默认阈值按小时标签计] → 先沿用 sklearn 默认；若 expect 用时/用量明显偏离历史量级，再单开头调参，不在本变更扩 scope。  
- [只读 status 在重建前仍看到 version 6 文件] → 符合 status 不训练；运维以 `legacy_model` 识别。

## Migration Plan

1. 部署新 `python-prediction` 镜像。  
2. 对已开通 Pro 的宝宝触发一次 infer 或 deliver，或等下一次历史变动，让 version 6 重建为 version 7。  
3. 再做一次 ensure 或快照刷新，确认展示里机器学习 `nextAt` 与 `lastStart`、预约项同为 unix 秒。  
4. 回滚：恢复旧镜像后，version 7 文件会被旧代码视为非当前版本并按旧 `squared_error` 重建，空卡问题会回来；回滚窗口内可接受。

## Open Questions

无。损失定为 `huber`；版本升到 7；不标准化；不补点。
