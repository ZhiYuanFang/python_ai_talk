# Tasks

## 1. Python 通俗进度告警

- [x] 1.1 非预约 CUD 告警改为用量优先、再用时、再次数；往常用量大于 0 时只按用量判断偏离。用一次喂养根用量偏离超过 30% 的 CUD 推理核对：该根告警讲用量，不先讲次数
- [x] 1.2 告警 `message` 改为通俗对照：含该根、今天实际值、往常大概值、比平时多还是少，以及判断时刻；不写就医。用同一次推理核对：文案能读到今天值与往常大概值，且不含「进度偏低」这种内部说法
- [x] 1.3 每条告警写出 `metricKind`、`todayValue`、`usualValue`、`unit`，并保留 `level`、`eventId`、`code`、`judgedAt`。用同一次推理核对：这些字段都能解析；非 CUD 推理不因本变更重算告警

## 2. Go 写回透传告警数字

- [x] 2.1 写回把 Python 给出的指标种类、今天值、往常值和单位写入展示与快照；非 CUD 写回保留上一份这些字段。用一次 CUD 写回和一次快照刷新核对：CUD 后快照能读到新字段，刷新后数字与上一份相同
- [x] 2.2 Hub 总览仍能读到告警 `message` 与 `code`。用一次总览只读核对：新通俗文案可见，运维表仍可显示 `code`

## 3. Flutter 相对日、藏 code、logo 与事件色

- [x] 3.1 卡底最重要一条改为相对日加时分、不写年，不展示 `code` 或 `level`，并带该根 logo 与事件色。用一条进度告警核对：卡底看不到 `progress_low` 或 `L1`，时刻不是 `MM-DD`，且有该根 logo 与颜色
- [x] 3.2 全文弹窗每条同样用相对日、不露 `code`/`level`，并带对应根 logo 与事件色；标题改为「今日关注」。用不少于两条告警的弹窗核对这几处

## 4. 发版范围与联调

- [x] 4.1 列出需发版进程：`python-prediction`、Go voice、Flutter App。核对未升 `MODEL_VERSION`，version 15 模型无需因本变更重建
- [x] 4.2 对同一满门槛宝宝做一次非预约 CUD：若某根进度偏离超过 30%，成功响应与写回展示含今天值、往常大概值与判断时刻；Flutter 卡底与弹窗为相对日、无 code、有该根 logo 与事件色

## Workflow follow-up

- 用户要求归档时再归档本变更，也再处理仍未归档的前序 prediction change。
- 归档时合并本 delta；若实现阶段已写妥主规格，可 `--skip-specs` 后删除本 change 目录。默认不保留 `openspec/changes/archive/`。
- 不编写测试文件；验收按 spec Scenario 与手工核对。
- 不部署，除非用户明确要求。
