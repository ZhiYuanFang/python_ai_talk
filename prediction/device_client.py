"""
prediction 出站 device HTTP

业务说明：
内部读取预约 nextAt。事件目录仍走 history event/options。
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from prediction.settings import device_service_url, internal_secret

logger = logging.getLogger(__name__)

_SECRET_HEADER = "X-Device-Gateway-Internal-Secret"


def fetch_appointment_next_at(device_no: str, event_id: int) -> int:
    """读取某预约根的约定 nextAt；失败返回 0。"""
    base = device_service_url()
    secret = internal_secret()
    if not base or not secret or event_id <= 0:
        return 0
    url = f"{base}/device/internal/api/appointment/next"
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.get(
                url,
                params={"deviceNo": device_no, "eventId": event_id},
                headers={_SECRET_HEADER: secret},
            )
            resp.raise_for_status()
            body: Any = resp.json()
    except Exception as exc:
        logger.warning("预约 nextAt 读取失败 eventId=%d err=%s", event_id, exc)
        return 0
    data = body.get("data") if isinstance(body, dict) else None
    if not isinstance(data, dict):
        return 0
    try:
        return int(data.get("nextAt") or 0)
    except (TypeError, ValueError):
        return 0
