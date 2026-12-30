# Proposal

## Why

unix 秒闸上线后，机器学习桶的坏 `nextAt` 已不再上卡，但现网 Pro 展示只剩预约。当前秒级 ML 窗按原估计器整窗重建后，时刻头权重仍会炸，infer 把所有非预约桶省略。需要让在线头在现有小时特征上重新给出与历史节律同量级的 unix 秒时刻，卡面才能重新出现机器学习预测。

## What Changes

- 按宝宝在线学习的时刻头、用时头、用量头 MUST 在现有混合特征与夜间维上保持逐条可更新，并且首训或重建后 MUST 给出与该宝宝已观察间隔、用时、用量同一量级的结果。特征里同时出现接近 0–1 的钟点维和按小时计的间隔/已过时长、以及偶发跨很多天的间隔时，MUST NOT 把时刻头训成非 unix 秒量级或让全部已发生桶都给不出未来时刻。
- 推理 MUST 继续只出口 unix 秒 `nextAt`；给不出合法未来时刻的桶仍省略。MUST NOT 用中位数、亲和、默认间隔或截断爆炸值补时刻。
- **BREAKING（模型文件）**：估计器行为变化后 `MODEL_VERSION` 升到 7。盘上 version 6 及更早文件视为 legacy，满 30 条后的下一次 train/infer/deliver 按当前 ML 窗重建。只读 status MUST NOT 把 version 6 报成已完成。
- 出口 JSON 字段、unix 秒闸、Go 写回与 1 小时裁定保持不变。本变更不增加 Hub 重训按钮，不改混合回看条数，不引入 torch。

## Capabilities

### New Capabilities

（无。稳住在线头并恢复 unix 秒 `nextAt` 仍归入既有 `prediction` 与 `protocol-contracts`。）

### Modified Capabilities

- `prediction`：在线估计器须在现有小时特征与偶发长间隔下仍学到历史量级；version 6 作废并重建；重建后须重新给出 unix 秒 `nextAt`，禁止补点。
- `protocol-contracts`：满门槛且完成当前版本重建后，成功 infer/deliver 在已发生非预约桶仍能给出未来时刻时，MUST 返回与 `startTime` 同量级的 unix 秒 `nextAt`，MUST NOT 因时刻头爆炸而对这些桶一律省略。

## Impact

- `prediction/trainer.py`、`prediction/settings.py`、`prediction/service.py`：更换更稳的在线头、升模型版本、legacy 重建与只读 status。
- 盘上 `model.joblib`：部署后 version 6 文件需在下次学习/推理路径重建。
- 需重部署：`python-prediction`。Go 写回闸与 Flutter 字段无需因本变更发版；展示数字会随新模型恢复。
- 与进行中的 `predict-ml-unix-second-next-at` 衔接：该变更继续负责单位与闸门；本变更负责闸后重新出数。部署后需对有效 Pro 宝宝做一次 infer/deliver 与快照刷新。
