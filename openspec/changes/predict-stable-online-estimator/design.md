# Design

## Context

见 `proposal.md`。当前 `prediction/trainer.py` 用三个 `MLPRegressor` 头做间隔、用时、用量，每次 `partial_fit` 只吃 1 条样本；sklearn 的 `partial_fit` 每次只跑 1 个 epoch。间隔和用时标签直接用秒，用量直接用 ml。现网已确认：`nextAt` 是上次发生后整 60 秒，非合并 expect 用时/用量是个位数。`infer_online` 还把小于 60 秒的正间隔抬成 60 秒，把未学会的输出显示成「加一分钟」。`is_online_model` 把 `version >= 3` 都当成当前在线模型。混合特征、近 100 条首训/重建、新增逐条学习、今日桶出口保持不变。

## Goals / Non-Goals

**Goals:**
- 换成能在逐条 `partial_fit` 下学到小数量级标签的在线估计器。
- 新模型给出的 `nextAt` 与非合并 expect 回到该宝宝历史量级。
- 旧 version 3 文件部署后作废，下次满门槛学习/推理时重建。

**Non-Goals:**
- 不改拉史窗口、首训门槛、mutation 契约、deliver 写 Redis、今日桶合并规则。
- 不回落亲和、中位数或基础轨来填 `nextAt`。
- 不引入 torch，不改 Hub/Flutter 字段。
- 不在 status 查询里顺手重建模型。

## Decisions

1. **估计器改为 sklearn `SGDRegressor.partial_fit`，三头仍分开**  
   线性在线回归对单条更新更稳，探索时同样合成史、标签即使用秒，睡眠间隔也能到小时量级。备选「继续 MLP，只把标签改成小时并回放近窗」否决：用户已选定换更稳估计器；MLP 即使用批量 400 轮、标签仍用秒也学不动。备选 `PassiveAggressiveRegressor` 可增量，但对步长更敏感，不作为首选。交叉项弱于 MLP，但混合特征仍包含其他事件的用量、用时和间隔，睡眠/喂养仍能互相进入同一线性头。镜像继续只用现有 sklearn。

2. **间隔和用时按小时学习，推理再乘回秒；用量保持 ml**  
   即使 SGD 能直接拟合秒，小时标签更不容易被步长带跑。`nextAt = lastStart + intervalSec` 的对外单位不变。用量本身已是几十到几百，不必再改出口单位。

3. **模型版本升到 4，version 3 视为 legacy**  
   `MODEL_VERSION` 改为 4。`is_online_model` 只接受当前版本。加载到旧 MLP 文件时与现在处理 version 2 一样：当作无在线模型，满 30 条则当次重建。status 只读，不写盘；`trained=false`，`legacy_model`，中文说明改为尚未换成当前在线模型，避免继续写「按桶模型」把 MLP 排除在外。

4. **去掉 60 秒地板，禁止用中位数冒充间隔**  
   正间隔按模型值计算 `nextAt`。非正则省略该桶。`bucketGaps` 中位数仍只给告警。这样若新模型仍给出过小间隔，会暴露为省略或过近时刻，而不是整齐的 +60 秒。

5. **旧文件等下次 train/infer/deliver 再重建，不做启动扫盘**  
   与当初作废按桶模型相同。status 先显示未完成；真正重建发生在学习或推理请求。不单独做迁移脚本。

## Risks / Trade-offs

- [SGD 是线性的，交叉影响弱于原 MLP 设想] → 特征仍混合多事件；先保证尺度正确。若以后要非线性，须另开变更并证明逐条在线可学。  
- [部署后短时间 Pro 未就绪] → 满 30 条的下一次 infer/deliver 当次重建；status 会显示 legacy/未完成。  
- [线性模型偶发给出非正间隔] → 省略该桶，不回落亲和或 60 秒地板。  
- [只读 status 在重建前仍看到旧文件] → 符合 status 不训练；运维以 `legacy_model` 识别。

## Migration Plan

1. 部署新 `python-prediction` 镜像。  
2. 对已开通 Pro 的宝宝触发一次 infer 或 deliver，或等下一次历史 CUD。  
3. 核对 Hub：`nextAt` 不再是上次之后整一分钟；非合并睡眠用时不再是个位数秒；配方奶用量不再是个位数。  
4. 回滚：恢复旧镜像后，version 4 文件会被旧代码的 `version >= 3` 继续加载，但旧 MLP 推理路径不认识 SGD 权重结构，回滚后应按旧逻辑把无法识别的文件当无模型并重建。若旧代码只判断 version，可能加载失败走 unreadable；回滚窗口内可接受重新首训。

## Open Questions

无。估计器定为 `SGDRegressor`；标签小时化；version 4 作废 MLP 文件；去掉 60 秒地板。
