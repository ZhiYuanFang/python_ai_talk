"""
Pro 学习送达：写 Redis、投延时 MQ、Refresh、PUBLISH

业务说明：
infer 路径仍只返回 JSON。仅 /internal/deliver 写 Go Redis。
失败保持推送键空，展示保留上一份。
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

from prediction.catalog import EventCatalog
from prediction.device_client import fetch_appointment_next_at
from prediction.forecast_off import (
    ForecastOffError,
    event_forecast_closed,
    filter_closed_forecast_items,
    load_forecast_off_ids,
)
from prediction.go_clients import notify_after_write, refresh_live_activity
from prediction.model_store import has_published_model
from prediction.redis_store import (
    delete_key,
    get_json,
    pro_alerts_key,
    pro_display_key,
    pro_eta_key,
    pro_pending_key,
    publish_display,
    set_json,
)
from prediction.samples import created_row_from_payload
from prediction.service import infer_device
from prediction.settings import MAX_DELAY_MS, lead_seconds
from prediction.mq_client import publish_delayed

logger = logging.getLogger(__name__)

_MSG = {
    "incomplete": "机器学习尚未完成，暂时无法给出 Pro 预测",
    "training": "正在训练预测模型，完成后会自动更新数字",
    "updating": "正在根据新记录更新预测，当前数字仍可参考",
    "failed": "这次预测更新失败，暂时仍显示上一份结果",
    "ready": "预测已更新",
}


def _empty_display() -> Dict[str, Any]:
    return {
        "events": [],
        "alerts": [],
        "activeEtas": [],
        "displayStatus": "incomplete",
        "message": _MSG["incomplete"],
    }


def load_display(device_no: str) -> Dict[str, Any]:
    raw = get_json(pro_display_key(device_no))
    if not isinstance(raw, dict):
        return _empty_display()
    events = raw.get("events") if isinstance(raw.get("events"), list) else []
    alerts = raw.get("alerts") if isinstance(raw.get("alerts"), list) else []
    etas = raw.get("activeEtas") if isinstance(raw.get("activeEtas"), list) else []
    status = str(raw.get("displayStatus") or "").strip() or "incomplete"
    message = str(raw.get("message") or "").strip() or _MSG.get(status, "预测状态暂时未知")
    out = {
        "events": events,
        "alerts": alerts,
        "activeEtas": etas,
        "displayStatus": status,
        "message": message,
    }
    if raw.get("sampleCount") is not None:
        out["sampleCount"] = raw.get("sampleCount")
    if raw.get("sampleGate") is not None:
        out["sampleGate"] = raw.get("sampleGate")
    return out


def _publish(device_no: str, display: Dict[str, Any]) -> None:
    payload = {
        "deviceNo": device_no,
        "events": display.get("events") or [],
        "alerts": display.get("alerts") or [],
        "activeEtas": display.get("activeEtas") or [],
        "displayStatus": display.get("displayStatus") or "",
        "message": display.get("message") or "",
        "sampleCount": display.get("sampleCount") or 0,
        "sampleGate": display.get("sampleGate") or 0,
    }
    publish_display(payload)


def mark_display(device_no: str, status: str, reason: str = "") -> Dict[str, Any]:
    cur = load_display(device_no)
    cur["displayStatus"] = status
    if status == "incomplete" and reason == "insufficient_samples":
        cur["message"] = "喂养记录还不够，暂时无法给出 Pro 预测"
    else:
        cur["message"] = _MSG.get(status, "预测状态暂时未知")
    set_json(pro_display_key(device_no), cur)
    _publish(device_no, cur)
    return cur


def _map_mutation(mutation: str, created_non_appointment: bool) -> str:
    raw = str(mutation or "").strip().lower()
    if raw in ("update", "delete", "rebuild"):
        return "rebuild"
    if raw in ("create",):
        return "create" if created_non_appointment else "none"
    if raw in ("ensure", "switch", "none"):
        return "none"
    if created_non_appointment:
        return "create"
    return "none"


def _pending_item(ev: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    event_id = int(ev.get("eventId") or 0)
    next_at = int(ev.get("nextAt") or 0)
    if event_id <= 0 or next_at <= 0:
        return None
    item: Dict[str, Any] = {
        "eventId": event_id,
        "nextAt": next_at,
    }
    title = str(ev.get("title") or "").strip()
    if title:
        item["title"] = title
    parent = str(ev.get("parentEventName") or "").strip()
    if parent:
        item["parentEventName"] = parent
    kind = str(ev.get("expectKind") or "").strip()
    if kind == "duration" and int(ev.get("expectDurationSec") or 0) > 0:
        item["expectKind"] = kind
        item["expectDurationSec"] = int(ev.get("expectDurationSec") or 0)
    elif kind == "amount" and float(ev.get("expectAmount") or 0) > 0:
        item["expectKind"] = kind
        item["expectAmount"] = ev.get("expectAmount")
        unit = str(ev.get("expectUnit") or "").strip()
        if unit:
            item["expectUnit"] = unit
    return item


def _strip_merge_expect(items: List[Dict[str, Any]], catalog: EventCatalog) -> None:
    for item in items:
        if catalog.is_merge_root(int(item.get("eventId") or 0)):
            item.pop("expectKind", None)
            item.pop("expectDurationSec", None)
            item.pop("expectAmount", None)
            item.pop("expectUnit", None)


def _merge_appointments(
    device_no: str,
    items: List[Dict[str, Any]],
    catalog: EventCatalog,
    closed_roots: Optional[set] = None,
) -> List[Dict[str, Any]]:
    seen = {int(it.get("eventId") or 0) for it in items}
    out = list(items)
    closed = closed_roots or set()
    for eid in catalog.appointment_ids():
        if eid in seen:
            continue
        # 关闭的预约根不再合并进 Pro pending。
        if event_forecast_closed(eid, closed, catalog):
            continue
        next_at = fetch_appointment_next_at(device_no, eid)
        if next_at <= 0:
            continue
        row: Dict[str, Any] = {"eventId": eid, "nextAt": next_at}
        title = catalog.title(eid)
        if title:
            row["title"] = title
        out.append(row)
        seen.add(eid)
    return out


def _eta_item(eta: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    leaf = int(eta.get("leafEventId") or 0)
    start_at = int(eta.get("startAt") or 0)
    if leaf <= 0 or start_at <= 0:
        return None
    root = int(eta.get("rootEventId") or 0) or leaf
    row: Dict[str, Any] = {
        "rootEventId": root,
        "leafEventId": leaf,
        "startAt": start_at,
        "expectEndAt": int(eta.get("expectEndAt") or 0),
    }
    hid = str(eta.get("historyId") or "").strip()
    if hid:
        row["historyId"] = hid
    title = str(eta.get("title") or "").strip()
    if title:
        row["title"] = title
    return row


def _publish_delays(device_no: str, items: List[Dict[str, Any]]) -> None:
    now = int(time.time())
    lead = lead_seconds()
    for it in items:
        next_at = int(it.get("nextAt") or 0)
        delay_ms = (next_at - lead - now) * 1000
        if delay_ms < 0:
            delay_ms = 0
        if delay_ms > MAX_DELAY_MS:
            continue
        payload = {
            "deviceNo": device_no,
            "eventId": int(it.get("eventId") or 0),
            "nextAt": next_at,
            "rail": "pro",
        }
        title = str(it.get("title") or "").strip()
        if title:
            payload["title"] = title
        if it.get("expectKind"):
            payload["expectKind"] = it.get("expectKind")
            if it.get("expectDurationSec"):
                payload["expectDurationSec"] = it.get("expectDurationSec")
            if it.get("expectAmount"):
                payload["expectAmount"] = it.get("expectAmount")
            if it.get("expectUnit"):
                payload["expectUnit"] = it.get("expectUnit")
        try:
            publish_delayed(delay_ms, payload)
        except Exception as exc:
            logger.warning("Pro 延时投递失败 eventId=%s err=%s", payload.get("eventId"), exc)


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
    """学习推理并权威写入 Pro 键。"""
    dn = str(device_no or "").strip()
    if not dn:
        raise ValueError("deviceNo 不能为空")
    trained = has_published_model(dn)
    mark_display(dn, "updating" if trained else "training")
    mut = _map_mutation(mutation, created_non_appointment)
    created_record = None
    if mut == "create" and created_non_appointment:
        created_record = created_row_from_payload(
            history_id=history_id,
            event_id=event_id,
            event_number=event_number,
            start_time=start_time,
            end_time=end_time,
        )
    try:
        infer = infer_device(
            dn,
            created_non_appointment=created_non_appointment,
            mutation=mut,
            created_record=created_record,
        )
    except Exception as exc:
        logger.warning("deliver infer 失败 deviceNoLen=%d err=%s", len(dn), exc)
        mark_display(dn, "failed")
        return {"ok": False, "reason": "infer_failed"}
    if not infer.get("ready"):
        reason = str(infer.get("reason") or "")
        mark_display(dn, "incomplete", reason)
        return {"ok": False, "reason": reason or "not_ready"}

    catalog = EventCatalog.load()
    try:
        closed_roots = load_forecast_off_ids(dn)
    except ForecastOffError as exc:
        logger.warning("deliver 读取关闭推演集合失败 deviceNoLen=%d err=%s", len(dn), exc)
        mark_display(dn, "failed")
        return {"ok": False, "reason": "forecast_off_unreadable"}

    items: List[Dict[str, Any]] = []
    for ev in infer.get("events") or []:
        if isinstance(ev, dict):
            row = _pending_item(ev)
            if row:
                items.append(row)
    _strip_merge_expect(items, catalog)
    # 写键前按关闭根过滤；学习与 infer JSON 仍覆盖全量桶。
    items = filter_closed_forecast_items(items, closed_roots, catalog)
    items = _merge_appointments(dn, items, catalog, closed_roots)

    if items:
        set_json(pro_pending_key(dn), items)
    else:
        delete_key(pro_pending_key(dn))

    alerts = []
    for a in infer.get("alerts") or []:
        if not isinstance(a, dict):
            continue
        eid = int(a.get("eventId") or 0)
        if event_forecast_closed(eid, closed_roots, catalog):
            continue
        alerts.append(
            {
                "level": int(a.get("level") or 0),
                "eventId": eid,
                "code": str(a.get("code") or ""),
                "message": str(a.get("message") or ""),
            }
        )
    set_json(pro_alerts_key(dn), alerts)

    etas: List[Dict[str, Any]] = []
    for eta in infer.get("activeEtas") or []:
        if isinstance(eta, dict):
            row = _eta_item(eta)
            if row:
                etas.append(row)
    set_json(pro_eta_key(dn), etas)

    display = {
        "events": items,
        "alerts": alerts,
        "activeEtas": etas,
        "displayStatus": "ready",
        "message": _MSG["ready"],
        "sampleCount": int(infer.get("sampleCount") or 0),
    }
    set_json(pro_display_key(dn), display)
    _publish_delays(dn, items)
    refresh_live_activity(dn)
    _publish(dn, display)
    notify_after_write(dn, int(wx_id or 0))
    return {"ok": True, "reason": ""}
