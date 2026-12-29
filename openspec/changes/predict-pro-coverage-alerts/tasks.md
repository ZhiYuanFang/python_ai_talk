# Tasks

## 1. Go 关闭根上报与存键

- [x] 1.1 在 cachekit 登记按宝宝关闭推演根集合键（建议 `voice:predict:forecastoff:{deviceNo}`，无 TTL），并确认键缺失可读成空集合（兄弟仓 `go_ai_talk`）
- [x] 1.2 实现已登录 `PUT /device/api/predict/forecast-off`：校验 `deviceNo`，全量覆盖写入根 `eventId` 列表；未登录拒绝。用一次关闭两根、再上报空列表，核对 Redis 内容被覆盖且空列表表示全部开启
- [x] 1.3 上报成功且该宝宝仍有有效 Pro 时异步通知 deliver（`mutation=none`），上报 HTTP 立即返回。核对请求未等待 Python，且 deliver 载荷不是 `create`
- [x] 1.4 确认 history CUD 后的既有 deliver 通知仍发出；Python 侧将自行读关闭集合，Go MUST NOT 回写 Pro pending

## 2. Flutter 上报关闭根

- [x] 2.1 关/开预测页根卡推演后，把当前关闭根全量上报到 forecast-off 接口；本地置灰、3 小时与 tip 过滤保持（兄弟仓 `flutter_ai_talk`）。手工关一张卡，核对请求 `eventIds` 含该根
- [x] 2.2 启动或进入预测页且已登录已绑定时，把本机已存关闭集合上报一次，避免服务端空集合。杀掉 App 再进预测页，核对会再报一次且集合与本地一致
- [x] 2.3 选用 Pro 时关根卡，待展示快照更新后，该根不再出现在 Pro `events`/预警；重新打开后，若模型仍给出正 `nextAt`，该根或其子桶回到快照

## 3. python-prediction 过滤写键并去掉 overdue

- [x] 3.1 `build_alerts` 不再产出 `code=overdue`；过期桶不得再出现「已超过预计时刻」。用一条已过 `nextAt` 的推理核对 infer/deliver 的 `alerts` 无 overdue，且 `long_gap`/`short_gap` 仍可出现
- [x] 3.2 deliver 写 pending、展示 `events` 与 `alerts` 前读取该宝宝关闭根集合；非合并根去掉全部子桶，关闭预约根不再合并进 pending。集合缺失视为全开；读取失败则本次写键失败并保留上一份展示
- [x] 3.3 关推演触发的 `mutation=none` 只推理过滤写键，不重建模型；关闭根的新记录仍增量学习。核对学习健康次数增加，且写键结果仍不含该关闭根
- [x] 3.4 保持：模型给出正间隔的开启已发生桶写入 Pro `events`；给不出正间隔则省略且不补中位数/亲和。非合并 AD 与 3D 均算出时两条都在 pending 中

## 4. 对照规格收口

- [x] 4.1 对照本 change 的 prediction / protocol-contracts delta Scenario 做手工核对：开启桶覆盖、模型失败不补、关非合并根拿掉子桶、关根仍学习、重开加回、无 overdue、`mutation=none` 不重建
- [x] 4.2 将已实现行为合并进本仓主规格 `openspec/specs/prediction/spec.md` 与 `openspec/specs/protocol-contracts/spec.md`，并同步兄弟仓 prediction 规格中的关闭根上报、Pro 过滤与 alerts 契约

## Workflow follow-up

- 用户要求归档时再合并 delta 并删除本 change 目录。
