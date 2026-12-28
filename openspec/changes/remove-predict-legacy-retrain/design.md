# Design

## Context

见 `proposal.md`。在线学习主路径已经是：无模型则当次首训/重建，新增则按未见记录 `partial_fit`，改删/补记则当次近 100 条重建，然后立刻推理。`prediction/service.py` 在增量学习成功后仍累加 `createsSinceTrain`，满 `MIN_NON_APPT`（30）就拉起后台线程 `_run_background_retrain`，用近 100 条再重建，并 `POST` voice `/voice/internal/api/predict/pro/retrain-done`。`model_store` 为此保留重训单飞与 `model.joblib.retrain` 旁路。infer 响应带 `retrainStarted`。Go 客户端仍解析该字段；本仓先停发，不改 Go。

## Goals / Non-Goals

**Goals:**
- 新增成功路径在返回 infer 结果后不再有后台学习副作用。
- 代码与规格都不再把「满 30 次新增」解释成重训阈值。
- 当次同步重建、首训门槛 30、在线增量学习保持原语义。

**Non-Goals:**
- 不改 MLP、特征、拉史窗口或 status 运维字段。
- 不在本仓改 Go `retrainStarted` / `retraining` / `retrain-done`。
- 不扫盘删除历史 meta 里残留的 `createsSinceTrain`。
- 不把 Hub SSE 未刷新问题纳入本变更。

## Decisions

1. **整段删除后台重训，而不是把阈值调高或改成定期重建**  
   在线学习已经在每次新增后更新权重；再后台重建会覆盖刚学完的模型，并让展示态出现「重训中」。备选「保留后台重建当漂移校正」否决：改删/补记已有同步重建，规格也禁止再等满 30 条。

2. **infer 不再返回有效的 `retrainStarted=true`**  
   字段可省略，或恒为 `false` 以兼容仍读取该键的 Go。本仓选定：成功与未就绪响应都不再把该字段当作业务信号；若为减少 Go 零值差异而保留键，MUST 恒为未启动。否决继续在满 30 时返回 `true`。

3. **prediction 去掉仅服务于回调的 voice 地址读取**  
   `voice_service_url()` 目前只给 `_notify_retrain_done` 用。删除回调后，prediction 配置不再读 `VOICE_SERVICE_URL`。talk 的 `app/config/settings.py` 不动。compose 里 prediction 服务当前本就未注入该变量。

4. **落盘仍原子替换，但不再使用重训旁路文件名**  
   `_persist` 现在 `publish_model(..., sidecar=True)` 写 `model.joblib.retrain` 再替换。后台重训删除后，增量学习与同步重建改走临时文件再 `os.replace` 即可。遗留的 `.retrain` 文件可忽略，不必启动时清扫。

5. **旧 meta 字段自然淘汰**  
   下次 `_persist` / `save_meta` 不再写入 `createsSinceTrain`。读到旧 meta 含该字段时忽略。不单独做迁移脚本。

## Risks / Trade-offs

- [MLP 长期只 `partial_fit` 可能漂移] → 改删/补记仍同步重建；不靠满 30 条后台重训纠偏。若以后要定期重建，须另开变更并写进规格。  
- [Go 仍可能把缺省 `retrainStarted` 当 false] → 与本变更目标一致，展示态不应再进入重训中。  
- [未归档的 online-ml / ml-rail change 仍写旧重训] → 本变更只改主规格增量；归档时以本 delta 与已写妥的在线学习主规格为准，勿把旧 ml-rail 重训条款合回去。

## Migration Plan

1. 部署新 `python-prediction` 镜像。  
2. 观察 infer 日志：新增后只有增量学习，不再出现后台重训/回调失败。  
3. 回滚：恢复旧镜像即可；盘上多出来的旧计数与 `.retrain` 文件不影响加载 version 3 模型。

## Open Questions

无。后台重训整段删除；`retrainStarted` 不再作为有效信号；Go 旧入口留待兄弟仓另清。
