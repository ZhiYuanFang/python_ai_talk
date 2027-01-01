"""
prediction 出站 history HTTP

业务说明：
事件目录仍走既有 HTTP。训推取史改读 ML Redis 窗，本模块不再为学习翻页 v2/list。
预约标志不在列表行上，须再拉事件目录解析 isAppointment。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Set

import httpx

from prediction.settings import history_service_url

logger = logging.getLogger(__name__)


def _unwrap_data(body: Any) -> Any:
    if isinstance(body, dict) and "data" in body:
        return body.get("data")
    return body


def _extract_list(body: Any) -> List[Dict[str, Any]]:
    payload = _unwrap_data(body)
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if isinstance(payload, dict):
        raw = payload.get("list")
        if isinstance(raw, list):
            return [x for x in raw if isinstance(x, dict)]
    return []


def _int_field(row: Dict[str, Any], *keys: str) -> int:
    for key in keys:
        if key in row and row[key] is not None:
            try:
                return int(row[key])
            except (TypeError, ValueError):
                continue
    return 0


def fetch_event_options() -> List[Dict[str, Any]]:
    """拉取事件目录（含 mergePredict/parentId/eventType/isAppointment/influenceEventIds）。"""
    base = history_service_url()
    if not base:
        raise RuntimeError("未配置 HISTORY_SERVICE_URL")
    url = f"{base}/device/history/api/event/options"
    with httpx.Client(timeout=15.0) as client:
        resp = client.get(url)
        resp.raise_for_status()
        return _extract_list(resp.json())


def fetch_appointment_event_ids() -> Set[int]:
    """事件目录中 isAppointment=true 的事件 id 集合。"""
    appt: Set[int] = set()
    for item in fetch_event_options():
        flag = item.get("isAppointment")
        if flag is None:
            flag = item.get("is_appointment")
        if flag is True or flag == 1 or str(flag).lower() == "true":
            eid = _int_field(item, "id", "eventId", "event_id")
            if eid > 0:
                appt.add(eid)
    return appt
