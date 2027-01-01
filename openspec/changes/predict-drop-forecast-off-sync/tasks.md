# Tasks

## 1. Go 去掉关闭集合与 pending 过滤

- [x] 1.1 去掉 `PUT /device/api/predict/forecast-off` 及关闭集合读写。用路由与写回源码核对：不再注册该接口，写回不再读取 `voice:predict:forecastoff:{deviceNo}`
- [x] 1.2 写回 pending、延时叫醒不再按关闭根过滤。用一次含旧关闭集、且 Python 仍给出该叶的写回核对：展示与 pending 仍含该叶
- [x] 1.3 关/开推演不再触发 `mutation=none` 写回。用拨开关路径源码核对：不再因开关调用 prediction 写回

## 2. Flutter 停止上报，本机开关保留

- [x] 2.1 进页与拨开关后不再全量上报关闭根。用预测页与开关源码核对：不再调用 `PUT /device/api/predict/forecast-off`
- [x] 2.2 本机开关仍藏卡面、接下来 3 小时、首页 tip 与小组件。用关闭某根后的本机过滤核对：这些出口不再展示该根，且未发上报请求

## 3. Python 残留与发版范围

- [x] 3.1 删除未接入推理的关闭集合只读模块与 Redis 键函数。用推理入口源码核对：infer/deliver 仍不对关闭根省略，且不再读取该键
- [x] 3.2 列出需发版进程：Go voice、Flutter；Python 删残留后可发 `python-prediction`。核对未升 `MODEL_VERSION`，version 15 模型无需因本变更重建

## Workflow follow-up

- 用户要求归档时再归档本变更，也再处理仍未归档的前序 prediction change。
- 归档时合并本 delta；若实现阶段已写妥主规格，可 `--skip-specs` 后删除本 change 目录。默认不保留 `openspec/changes/archive/`。
- Flutter 仓内「必须上报关闭根」的规格在实现时一并改掉。
- 不编写测试文件；验收按 spec Scenario 与手工核对。禁止为对齐断言修改既有 Go 测试。
- 不部署，除非用户明确要求。
