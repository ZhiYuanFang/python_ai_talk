"""
按根对比今天此刻与模型给出的往常进度

业务说明：
仅非预约 CUD 时计算。往常进度由进度头给出。
相对往常上下浮动超过 30% 才提醒关注；次数往常小于 1、用量或用时往常为 0 不警告。
文案点名判断时刻，不写就医，也不再使用间隔中位。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from prediction.catalog import EventCatalog
from prediction.samples import sort_mixed_oldest_first
from prediction.time_units import is_unix_seconds
from prediction.trainer import _shanghai_day_start, predict_usual_progress, progress_until

_SHANGHAI = timezone(timedelta(hours=8))
_RATIO = 0.30


def _clock_text(ts: int) -> str:
    if not is_unix_seconds(ts):
        return ""
    return datetime.fromtimestamp(int(ts), tz=_SHANGHAI).strftime("%m-%d %H:%M")


def _roots(ordered: List[Dict[str, Any]], catalog: EventCatalog) -> List[int]:
    roots = set()
    for row in ordered:
        eid = int(row.get("eventId") or row.get("event_id") or 0)
        if eid <= 0:
            continue
        root = catalog.root_id(eid) or eid
        if root > 0 and not catalog.is_appointment(root):
            roots.add(int(root))
    return sorted(roots)


def build_progress_alerts(
    model: Dict[str, Any],
    rows_newest_first: List[Dict[str, Any]],
    catalog: EventCatalog,
    judged_at: int,
) -> List[Dict[str, Any]]:
    """CUD 判断时刻下，按根比较今天现状与往常进度。"""
    if not is_unix_seconds(judged_at):
        return []
    ordered = sort_mixed_oldest_first(rows_newest_first)
    day_start = _shanghai_day_start(judged_at)
    clock = _clock_text(judged_at)
    alerts: List[Dict[str, Any]] = []
    for root_id in _roots(ordered, catalog):
        today_count, today_amt, today_dur = progress_until(
            ordered, catalog, root_id, day_start, int(judged_at)
        )
        usual_count, usual_amt, usual_dur = predict_usual_progress(
            model, ordered, catalog, root_id, int(judged_at)
        )
        title = catalog.title(root_id) or f"事件{root_id}"
        hit = _deviation(today_count, usual_count, kind="count")
        if hit is None:
            hit = _deviation(today_amt, usual_amt, kind="amount")
        if hit is None:
            hit = _deviation(today_dur, usual_dur, kind="duration")
        if hit is None:
            continue
        high, _kind = hit
        direction = "偏高" if high else "偏低"
        alerts.append(
            {
                "level": 2 if high else 1,
                "eventId": root_id,
                "code": "progress_high" if high else "progress_low",
                "message": f"依据 {clock}，{title}到该时刻的进度{direction}，请关注{title}",
                "judgedAt": int(judged_at),
            }
        )
    alerts.sort(key=lambda a: (-int(a.get("level") or 0), int(a.get("eventId") or 0)))
    return alerts


def _deviation(today: float, usual: float, *, kind: str) -> tuple[bool, str] | None:
    """超过 30% 返回 (是否偏高, 指标名)。接近 0 的往常进度不警告。"""
    if kind == "count" and usual < 1:
        return None
    if kind != "count" and usual <= 0:
        return None
    if usual <= 0:
        return None
    if abs(float(today) - float(usual)) / float(usual) <= _RATIO:
        return None
    return float(today) > float(usual), kind
