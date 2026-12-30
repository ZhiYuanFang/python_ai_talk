"""
Pro 学习送达：只返回预测 JSON

业务说明：
infer 与 deliver 都可取窗推理，成功只返回原料 JSON。
CUD 在当前模型可用时不再当次重建；rebuild 才近窗重训。
写 Pro Redis、1 小时裁定、PUBLISH 由 Go 完成。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from prediction.samples import created_row_from_payload
from prediction.service import infer_device

logger = logging.getLogger(__name__)


def _map_mutation(mutation: str, created_non_appointment: bool) -> str:
    raw = str(mutation or "").strip().lower()
    # CUD 保持原语义：有模型时只取窗推理；rebuild 才是刷新重训。
    if raw in ("update", "delete", "rebuild", "create"):
        if raw == "create" and not created_non_appointment:
            return "none"
        return raw
    if raw in ("ensure", "switch", "none", "retrain"):
        return "none"
    if created_non_appointment:
        return "create"
    return "none"


def deliver_device(
    device_no: str,
    mutation: str = "",
    created_non_appointment: bool = False,
    wx_id: int = 0,
    history_id: int = 0,
    event_id: int = 0,
    event_number: float = 0,
    start_time: int = 0,
    end_time: int = 0,
) -> Dict[str, Any]:
    """学习推理并返回预测 JSON，不写 Pro 键。"""
    _ = wx_id
    dn = str(device_no or "").strip()
    if not dn:
        raise ValueError("deviceNo 不能为空")
    mut = _map_mutation(mutation, created_non_appointment)
    created_record: Optional[Dict[str, Any]] = None
    if mut == "create" and created_non_appointment:
        created_record = created_row_from_payload(
            history_id=history_id,
            event_id=event_id,
            event_number=event_number,
            start_time=start_time,
            end_time=end_time,
        )
    infer = infer_device(
        dn,
        created_non_appointment=created_non_appointment,
        mutation=mut,
        created_record=created_record,
    )
    logger.info(
        "deliver 只返回 JSON deviceNoLen=%d ready=%s mutation=%s",
        len(dn),
        bool(infer.get("ready")),
        mut,
    )
    return infer
