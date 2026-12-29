# Spec Delta

## MODIFIED Requirements

### Requirement: Go 写回 Pro 键内部契约

刷新快照、history CUD、关/开推演、ensure 与切到 Pro 需要更新 Pro 数字时，Go MUST 调用 prediction 取得 JSON，再裁定并写入 Pro Redis 键，MUST NOT 再要求 Python 写这些键。成功写回后 Go MUST PUBLISH `app:predict:pro:notify`，载荷 MUST 为裁定后的展示 JSON。CUD 后写回失败时 Pro pending MUST 保持空，MUST NOT 用基础轨回填。关闭集合读取失败 MUST NOT 单独构成写回失败。

#### Scenario: 刷新后由 Go PUBLISH

- **WHEN** 已选用 Pro 的快照刷新触发异步重算且裁定成功
- **THEN** Go MUST 写回展示键
- **AND** MUST PUBLISH 裁定后的展示
- **AND** Python MUST NOT 为此次重算写 Pro 键

#### Scenario: CUD 失败不回填基础轨

- **WHEN** CUD 已清空 Pro imminent，随后 prediction HTTP 失败或 Go 写回失败
- **THEN** Go MUST NOT 用基础轨列表写入 Pro 键

#### Scenario: 关闭集合读失败仍写回

- **WHEN** CUD 已清空 Pro imminent，随后 Python 返回可用 JSON，但关闭集合 Redis 读取失败
- **THEN** Go MUST 按全部根推演开启继续写回 pending 与展示
- **AND** MUST NOT 仅因该次读取失败让 Pro pending 保持空

### Requirement: 预测推演关闭根 SHALL 按宝宝上报并持久化

已登录客户端 MUST 能按 `deviceNo` 上报当前关闭推演的根 `eventId` 全量集合。Go MUST 按宝宝覆盖写入该集合，MUST NOT 按 `wxId` 分存。空列表 MUST 表示全部根推演开启。上报成功且该宝宝仍有有效 Pro 绑定时，Go MUST 异步向 prediction 取数且 `mutation=none`，再按关闭集合过滤 Pro pending 并写回展示与推送键，MUST NOT 等待该重算完成才返回上报 HTTP。未登录 MUST 拒绝。写回后的展示快照 MUST 仍可含关闭根。

#### Scenario: 关闭根上报后触发 Pro 重写

- **WHEN** 已登录用户关闭某根推演并成功上报该宝宝关闭集合
- **THEN** Go MUST 持久化该集合
- **AND** MUST 异步取数并写回，且不得把这次当成新增学习

#### Scenario: 空集合表示全部开启

- **WHEN** 客户端上报关闭集合为空
- **THEN** Go MUST 将该宝宝视为无关闭根
- **AND** 随后写键 MUST NOT 仅因关闭集合丢掉已算出的开启桶

#### Scenario: 关根后展示仍可含该根

- **WHEN** 已登录用户关闭某根推演，随后 Pro 写回成功，且该根仍有未来正 `nextAt`
- **THEN** 展示快照 `events` MUST 仍可含该根或其子桶
- **AND** Pro pending MUST NOT 再含该根或其子桶
