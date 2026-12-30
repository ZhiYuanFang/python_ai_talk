# Tasks

## 1. Python Pro 出口

- [x] 1.1 用量头出口按半档向上把正用量收成整数：`120.4` 为 `120`，`120.5` 为 `121`；收成后不再为正时省略 `expectKind=amount`。禁止用 Python 内置银行家 `round()`。用推理 JSON 核对配方奶正 `expectAmount` 为整数，且不再出现小数
- [x] 1.2 装饰出口对 `expectAmount` 再收一次整数，缺正整数时剥掉用量格。用同一份装饰后 JSON 核对 `expectAmount` 仍为整数
- [x] 1.3 `MODEL_VERSION`、估计器、特征与历史实记用量保持现状。用代码路径核对本次只改预估用量出口精度，version 9 文件仍可加载推理

## 2. talk 基础轨与问答

- [x] 2.1 近 7 日算法把预计用量中位数收成正整数；收成后不再为正时视为没有用量。用算法结果核对小数中位数变成整数，时长格不变
- [x] 2.2 读取 Go 格子、快照缓存与用量播报时，旧小数按同一规则收成整数再念；收成 `0` 视为该格没有用量，按既有缺格处理。用问「下一次配方奶要多少」且格子为 `120.4` 的路径核对回答依据 `120`，不念小数
- [x] 2.3 历史实记用量不改。用记下 `120.5` 后的预测路径核对训练/历史仍是原值，仅预估用量为整数

## 3. Go 写回与推送

- [x] 3.1 写回 pending、展示快照与叫醒前，把正 `expectAmount` 收成整数；旧小数同样收。收成后不再为正时省略用量格。用 Python 给出 `120.4` 的写回 JSON 核对展示与 pending 为 `120`
- [x] 3.2 到点叫醒与 `formatExpectAmountNumber` 只输出整数。用叫醒条目 `120.5` 核对文案为 `121`，不带小数
- [x] 3.3 快照 GET 与内部 imminent GET 对外给出整数用量。用旧 Redis 小数条目的 GET 核对响应已是整数

## 4. Flutter 卡面与准确率

- [x] 4.1 预测卡 `_formatExpectAmountNumber` 与本地基础轨预估用量只显示整数；旧快照小数按同一规则收成。用卡面 `120.4` 核对显示 `120`，不再留 1 位小数
- [x] 4.2 准确率标签里的预估用量显示整数；实记用量格式不动。用预估 `120.5`、实记仍可带小数的样本核对预估标签为 `121`

## 5. 联调核对

- [x] 5.1 一次完整 Pro 刷新或 CUD 写回后，核对 Python JSON、Go 展示/pending、Flutter 卡面、talk 用量问答的预估用量都是同一整数。基础轨小数中位数同样收成整数
- [x] 5.2 列出需发版进程：`python-prediction`、talk、Go voice、Flutter 预测页。核对未升模型版本，旧 version 9 文件无需重建

## Workflow follow-up

- 用户要求归档时再归档本变更，也再处理仍未归档的 `predict-pro-leaf-winner-results`、`predict-tree-root-events`。
- 归档时合并本 delta；若实现阶段已写妥主规格，可 `--skip-specs` 后删除本 change 目录。默认不保留 `openspec/changes/archive/`。
- 部署后对已开通 Pro 的宝宝触发一次 infer、deliver 或快照刷新，旧 Redis 小数用量才会被写成整数。
- 本仓 apply 先完成 Python 与 talk；Go / Flutter 任务需在对应兄弟仓落地后再做联调。
