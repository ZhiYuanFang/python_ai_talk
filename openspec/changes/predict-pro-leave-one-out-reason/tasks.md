# Tasks

## 1. Python 计算并出口预测原因

- [x] 1.1 完整推理后，对特征窗最近最多 32 条混合记录逐条抽掉并重推该叶，按 `|ΔnextAt|` 再比 expect 差值取前 3 条。用一次含多于 3 条混合记录的睡眠推理核对：原因影响列表至多 3 条，且每条带被抽掉记录身份与差值
- [x] 1.2 叶子原因写入往常间隔、已观察用时或用量，以及本次 `nextAt` 与 expect 结论；中位不得改写 `nextAt`。用一次睡眠推理和一次配方奶推理核对：睡眠原因含已观察用时，配方奶原因含已观察用量，且 `nextAt` 仍等于未做 leave-one-out 时的模型出口
- [x] 1.3 进行中 ETA 在当前墙钟估时后做同样的抽掉重推，原因含已观察用时、最多 3 条影响与 `expectEndAt`。用一次进行中睡眠核对：ETA 原因查询仍按当前时刻，结论含该 `expectEndAt`
- [x] 1.4 `_decorate_item` 与 infer/deliver 成功 JSON 带上叶子与 ETA 原因；不升 `MODEL_VERSION`。用一次本地 infer 核对成功 `events` 与 `activeEtas` 能读到原因，且当前 version 12 模型仍可直接推理

## 2. Go 写回展示并让 Hub 读到原因

- [x] 2.1 prediction 客户端与展示条目解析并保存叶子 `reason` 与 ETA `reason`。用一份含原因的 Python JSON 走写回核对：展示 `events` 与 `activeEtas` 仍含该原因
- [x] 2.2 pending 不携带原因。用同一次写回核对：pending 项没有原因字段，展示项仍有
- [x] 2.3 Hub `device-overview` 返回展示里的原因，`history.html` 总览可展开看到往常、最多 3 条影响与本次结论。用一次总览刷新核对：Pro 行与 ETA 行能看到原因，且该次总览没有触发重新推理

## 3. Flutter Pro 卡展示原因

- [x] 3.1 Pro 快照解析叶子与 ETA 原因。用一份含原因的展示 JSON 核对：解析后能读到往常、不超过 3 条影响与本次结论
- [x] 3.2 Pro 预测卡展示同一份原因，基础轨卡不因本变更改写。用一张有原因的 Pro 睡眠卡核对照面能看到三段原因，基础轨卡仍无这套原因

## 4. 联调核对

- [ ] 4.1 Hub 总览对同一宝宝：睡眠 `nextAt` 原因含往常间隔与用时、最多 3 条带差值的影响事件，以及本次时刻与用时结论
- [ ] 4.2 进行中睡眠 ETA 在 Hub 能看到已观察用时、最多 3 条影响与预计结束时刻
- [x] 4.3 列出需发版进程：`python-prediction`、Go voice（含 Hub 静态页）、Flutter。核对未升 `MODEL_VERSION`

## Workflow follow-up

- 用户要求归档时再归档本变更，也再处理仍未归档的前序 prediction change。
- 归档时合并本 delta；若实现阶段已写妥主规格，可 `--skip-specs` 后删除本 change 目录。默认不保留 `openspec/changes/archive/`。
- 本仓 apply 先完成 Python；Go 与 Flutter 任务需在兄弟仓落地后再做联调。
- 不编写测试文件；验收按 spec Scenario 与手工核对。
- 不部署，除非用户明确要求。
