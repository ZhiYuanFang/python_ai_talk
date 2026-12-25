"""
prediction 出站 history HTTP

业务说明：
只走既有 GET /device/history/api/v2/list 的 page+pageSize，禁止传 limit。
预约标志不在列表行上，须再拉事件目录解析 isAppointment。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Iterator, List, Set

import httpx

from prediction.settings import LIST_PAGE_SIZE, history_service_url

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
    """拉取事件目录（含 mergePredict/parentId/eventType/isAppointment）。"""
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


def iter_history_pages(device_no: str) -> Iterator[List[Dict[str, Any]]]:
    """
    按页产出 v2/list 行。

    MUST 使用 page+pageSize，MUST NOT 传 limit（limit 会把 page 固定为 1）。
    列表按 id 倒序；调用方可在凑满窗口后停止，不必拉完全量。
    """
    base = history_service_url()
    if not base:
        raise RuntimeError("未配置 HISTORY_SERVICE_URL")
    dn = str(device_no or "").strip()
    if not dn:
        raise ValueError("deviceNo 不能为空")
    url = f"{base}/device/history/api/v2/list"
    page = 1
    seen = 0
    with httpx.Client(timeout=20.0) as client:
        while True:
            params = {
                "deviceNo": dn,
                "page": page,
                "pageSize": LIST_PAGE_SIZE,
            }
            resp = client.get(url, params=params)
            resp.raise_for_status()
            body = resp.json()
            rows = _extract_list(body)
            if not rows:
                break
            yield rows
            seen += len(rows)
            payload = _unwrap_data(body)
            total = 0
            if isinstance(payload, dict):
                try:
                    total = int(payload.get("total") or 0)
                except (TypeError, ValueError):
                    total = 0
            if len(rows) < LIST_PAGE_SIZE:
                break
            if total > 0 and seen >= total:
                break
            page += 1
            if page > 500:
                logger.warning("history 分页超过上限 deviceNoLen=%d", len(dn))
                break


def fetch_all_history_pages(device_no: str) -> List[Dict[str, Any]]:
    """分页拉全量历史。新路径优先按窗口早停，避免每次推理拉完全量。"""
    out: List[Dict[str, Any]] = []
    for rows in iter_history_pages(device_no):
        out.extend(rows)
    return out
