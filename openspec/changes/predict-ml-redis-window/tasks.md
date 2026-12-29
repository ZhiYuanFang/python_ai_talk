# Tasks

## 1. Go 全量 list 缓存与翻页

- [x] 1.1 将 `history:record:list` TTL 从 60 秒改为 6 小时，并确认 CUD patch 成功后续期为 6 小时（兄弟仓 `go_ai_talk`）
- [x] 1.2 让 `GET /device/history/api/list` 与 `GET /device/history/api/v2/list`（含后台分页）优先读全量 list 缓存，命中后按既有过滤与 `id` 倒序切页；miss 时回源 MySQL 并回填。用同一 `deviceNo` 连续翻两页核对：第二次不再按页打库，且 `list`/`total`/`page`/`pageSize` 与改前契约一致
- [x] 1.3 确认 filter、piece、latest 路径与 TTL 未被本次改动，抽查其现有行为仍可用

## 2. Go ML 窗维护

- [x] 2.1 新增按宝宝 ML 窗键（无 TTL），预热时从 MySQL 写入去掉预约后按 `startTime` 最近最多 1000 条非预约；ensure 与切 Pro 需训推时先异步预热再通知 Python，且开通/切轨 HTTP 立即返回
- [x] 2.2 history 非预约 C/U/D 后维护该窗：新增插入并裁到 1000，修改替换对应行，删除后不足 1000 且库中仍有更早非预约则补一条；窗 miss 且仍有有效 Pro 时先重建再通知。预约新增不改窗、不触发间隔学习
- [x] 2.3 该宝宝已无任何有效 Pro 绑定，或宝宝号迁移时立刻删除 ML 窗；再开通后须能重新预热出窗
- [x] 2.4 扩展 deliver 通知：`mutation=create` 且非预约为新增时携带 `historyId`、`eventId`、`eventNumber`、`startTime`、`endTime`；CRUD HTTP 仍不等待 Python

## 3. python-prediction 改读 ML 窗

- [x] 3.1 将首训/重建窗口改为 1000 条，样本、推理特征与只读门槛计数改为读取 ML 窗；这些路径不再翻页请求 `v2/list`。窗缺失时返回失败或未就绪，不编造样本
- [x] 3.2 deliver 新增路径用请求中的该条记录做增量学习，特征可读当时窗；U/D/补记按窗内近 1000 条重建。确认进程不落历史副本，重部署后仍从窗取史
- [ ] 3.3 保持 deliver 写 Pro 键并 PUBLISH `app:predict:pro:notify`；prediction 仍不对 App 提供 SSE。手工走一遍新增与改删：CRUD 先返回，随后 Hub SSE 能收到更新后的预测

## 4. 对照规格收口

- [ ] 4.1 对照本 change 的 prediction / protocol-contracts delta Scenario 做手工核对：满 30 条用最多 1000 条首训、翻页命中缓存、新增带行、改删按窗重建、到期删窗
- [x] 4.2 将已实现行为合并进本仓主规格 `openspec/specs/prediction/spec.md` 与 `openspec/specs/protocol-contracts/spec.md`，并同步兄弟仓 history-feeding / prediction 相关规格中的 TTL、翻页与窗维护条文

## Workflow follow-up

- 用户要求归档时再合并 delta 并删除本 change 目录。
