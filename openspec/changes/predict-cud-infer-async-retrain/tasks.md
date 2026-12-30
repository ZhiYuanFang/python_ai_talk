# Tasks

## 1. Python CUD 先推理与同步闸

- [x] 1.1 已有当前版本模型且特征维数一致时，deliver 的 `create` / `update` / `delete` 改为取当时 ML 窗、用当前模型推理并返回，不得在该次请求内整模重建。用一次未满 24 小时的新增路径核对返回预测来自重建前模型，且 `trainedAt` 不变
- [x] 1.2 无当前版本模型、旧版本、秒级量级异常或特征维数不符时，infer / deliver 仍当次近窗重建后再推理。用一份维数不符的当前版本文件走 CUD 或 `none` 路径，核对会重建且不会用旧权重出 `nextAt`
- [x] 1.3 `mutation=none` 的关推演、ensure、切轨与语音 infer 在模型可用且维数一致时仍只推理。用一次 `none` deliver 核对不会 fit，也不会改 `trainedAt`
- [x] 1.4 快照刷新使用的 `mutation=rebuild` 在满 30 条时先按当时近窗重训，再用新模型推理返回。用一次 rebuild deliver 核对 `trainedAt` 更新，返回结果来自新模型

## 2. 24 小时异步重训与回调

- [x] 2.1 CUD 当次推理返回后，若 `trainedAt` 距今已满 24 小时，按宝宝单飞启动异步近窗重训；未满 24 小时不得启动。用把 `trainedAt` 拨到 24 小时前的新增路径核对先返回旧模型预测，随后盘上模型被替换
- [x] 2.2 异步重训成功后向 voice `POST /voice/internal/api/predict/pro/retrain-done`，携带 `deviceNo` 与内部密钥；重训失败不得回调成功，也不得推翻已返回的第一次推理。用一次成功重训日志核对发出回调，用一次失败路径核对不发成功回调
- [x] 2.3 满 24 小时且已启动异步重训时，infer/deliver 成功响应允许 `retrainStarted=true`；未启动时保持未启动。用满 24 小时与未满 24 小时各一次 CUD 响应核对

## 3. Go 刷新、二次写回与 1 小时留旧

- [x] 3.1 `GET` Pro 快照仍先返回旧展示；随后异步取数改为 `mutation=rebuild`，不得再送只读 `none`。用一次手动刷新核对 GET 立即返回，且 prediction 收到 rebuild
- [x] 3.2 接回 `retrain-done`：校验内部密钥后，对该宝宝再取当前预测 JSON 并写回。用一次重训完成回调核对会二次写回并 PUBLISH
- [x] 3.3 手动刷新 rebuild 写回与重训完成二次写回允许突破 1 小时留旧，改用本次 Python 的 `nextAt` 与 expect。用旧猜仍在未来、刷新或二次写回后的展示核对数字已换成新模型结果
- [x] 3.4 普通 CUD 第一次写回仍套 1 小时留旧；真记下的那一叶仍立刻作废旧猜。用未满 24 小时的配方奶新增核对：配方奶换新猜，未发生的其它叶仍留旧

## 4. 联调核对

- [ ] 4.1 一次未满 24 小时的 CUD 后，核对展示很快结束「更新中」，且没有当次重建；再手动刷新，核对会重训并突破 1 小时留旧换数
- [ ] 4.2 一次满 24 小时的 CUD 后，核对先写回当前模型结果，重训完成后二次写回换成新模型数字
- [x] 4.3 列出需发版进程：`python-prediction` 与 Go voice。核对未升 `MODEL_VERSION`，Flutter 无需因本变更发版

## Workflow follow-up

- 用户要求归档时再归档本变更，也再处理仍未归档的前序 prediction change。
- 归档时合并本 delta；若实现阶段已写妥主规格，可 `--skip-specs` 后删除本 change 目录。默认不保留 `openspec/changes/archive/`。
- 本仓 apply 先完成 Python；Go 任务需在兄弟仓 `go_ai_talk` 落地后再做联调。
- 不编写测试文件；验收按 spec Scenario 与手工核对。
- 不部署，除非用户明确要求。
