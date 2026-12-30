# Proposal

## Why

每次 history CUD 都在当次请求里按近 1000 条整模重建，本地满窗拟合大约要二十秒，展示会长时间停在「更新中」，单 worker 的 `python-prediction` 也会被堵住。CUD 之后立刻变化的是当前窗特征，不是必须马上换权重。用户要求：CUD 后先用当前模型配新特征立刻预测；距上次成功训练满 24 小时再异步重训，训完二次写回并允许突破 1 小时留旧；特征维数变化时仍同步重建；前端手动刷新改为每次重训。

## What Changes

- 已有当前版本在线模型、且特征维数与当前目录/窗一致时，非预约 `create` / `update` / `delete` 以及补记 MUST 用当时 ML 窗重算特征，并用当前模型立刻推理、返回本次预测。MUST NOT 再在该次 CUD 请求内整模重建。
- 上述 CUD 当次返回之后，若 `trainedAt` 距今已满 24 小时，系统 MUST 按当时近窗异步重训。未满 24 小时 MUST NOT 仅因这次 CUD 启动重训。当天没有任何 CUD、也没有手动刷新时，MUST NOT 仅因墙钟满 24 小时主动重训。
- 异步重训成功后，prediction MUST 通知 Go 做二次写回。该次写回 MUST 允许突破 1 小时留旧，按新模型推理结果更换仍有效的 `nextAt` 与 expect。
- **BREAKING（刷新路径）**：已选用 Pro 的前端手动刷新（`GET` Pro 快照）仍 MUST 先返回旧展示；随后异步取数 MUST 先按当时近窗重训，再用新模型推理写回。该次写回 MUST 允许突破 1 小时留旧。
- 盘上无当前版本模型、旧版本、秒级量级异常，或特征维数与当前目录/窗不符时，下一次 train、infer 或 deliver MUST 仍当次同步重建后再给出预测。维数不符时 MUST NOT 用旧模型硬推。
- 关推演、ensure、切轨、语音只读 infer MUST 仍只推理，MUST NOT 仅因这些路径重训。无模型或维数/版本不可用时，这些路径仍走既有同步重建闸。
- 无当前模型时的首训门槛 30 条、近窗最多 1000 条、出口 JSON 字段保持不变。本变更不改估计器种类、不升 `MODEL_VERSION`、不编写测试文件。

## Capabilities

### New Capabilities

（无。CUD 先推理、24 小时异步重训与刷新重训仍归入既有 `prediction` / `protocol-contracts`。）

### Modified Capabilities

- `prediction`：CUD 改为先用当前模型配新特征推理；满 24 小时异步重训并二次写回；维数变化同步重建；手动刷新每次重训；重训后写回可突破 1 小时留旧。
- `protocol-contracts`：deliver / 写回区分 CUD 只推理、刷新重训与重训完成二次写回；恢复重训完成回调；刷新与二次写回可突破 1 小时留旧。

## Impact

- `prediction/service.py`、`prediction/deliver.py`、`prediction/api/routes/internal.py`：CUD 不再当次重建；24 小时异步重训；维数/版本闸仍同步重建；训完回调 voice。
- 兄弟仓 `go_ai_talk`：快照刷新改为触发重训；写回识别刷新与重训完成；二次写回与刷新写回突破 1 小时留旧；接回 `retrain-done`。
- 需重部署：`python-prediction` 与 Go voice。Flutter 字段无需因本变更发版。talk 只读 infer 保持只推理。
- 仍未归档的 `predict-per-leaf-expect-heads` 等 change 不代替本变更归档。
