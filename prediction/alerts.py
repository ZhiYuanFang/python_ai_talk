"""
按根对比今天此刻与模型给出的往常进度

业务说明：
仅非预约 CUD 时计算。往常进度由进度头给出。
相对往常上下浮动超过 30% 才提醒关注；次数往常小于 1、用量或用时往常为 0 不警告。
一条告警只讲一项：往常用量大于 0 时讲用量，否则往常用时大于 0 时讲用时，否则讲次数。
文案用通俗数字对照今天与往常，点名判断时刻，不写就医。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Tuple

from prediction.catalog import EventCatalog
from prediction.samples import sort_mixed_oldest_first
from prediction.time_units import is_unix_seconds
from prediction.trainer import _root_member_ids, _shanghai_day_start, predict_usual_progress, progress_until

_SHANGHAI = timezone(timedelta(hours=8))
_RATIO = 0.30


def _clock_text(ts: int) -> str:
    if not is_unix_seconds(ts):
        return ""
    return datetime.fromtimestamp(int(ts), tz=_SHANGHAI).strftime("%H:%M")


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


def _amount_unit(catalog: EventCatalog, root_id: int) -> str:
    """用量单位取该根，否则取第一个有单位的用量子孙。"""
    unit = catalog.unit(root_id)
    if unit:
        return unit
    for eid in sorted(_root_member_ids(catalog, root_id)):
        if catalog.event_type(eid) != "number":
            continue
        unit = catalog.unit(eid)
        if unit:
            return unit
    return ""


def _round_int(value: float) -> int:
    return int(round(float(value)))


def _duration_text(seconds: float) -> str:
    total = max(0, _round_int(seconds))
    hours, rem = divmod(total, 3600)
    minutes = rem // 60
    if hours and minutes:
        return f"{hours}小时{minutes}分钟"
    if hours:
        return f"{hours}小时"
    return f"{minutes}分钟"


def _metric_phrase(kind: str, value: float, unit: str, *, approx: bool) -> str:
    prefix = "大约 " if approx else ""
    if kind == "duration":
        return f"{prefix}{_duration_text(value)}"
    number = _round_int(value)
    suffix = unit or ""
    return f"{prefix}{number}{suffix}"


def _pick_metric(
    today_count: float,
    today_amt: float,
    today_dur: float,
    usual_count: float,
    usual_amt: float,
    usual_dur: float,
) -> Tuple[str, float, float] | None:
    """往常用量大于 0 只看用量；否则往常用时大于 0 只看用时；否则看次数。"""
    if usual_amt > 0:
        return "amount", today_amt, usual_amt
    if usual_dur > 0:
        return "duration", today_dur, usual_dur
    return "count", today_count, usual_count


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
        picked = _pick_metric(
            today_count, today_amt, today_dur, usual_count, usual_amt, usual_dur
        )
        if picked is None:
            continue
        kind, today_value, usual_value = picked
        hit = _deviation(today_value, usual_value, kind=kind)
        if hit is None:
            continue
        high, _kind = hit
        title = catalog.title(root_id) or f"事件{root_id}"
        if kind == "amount":
            unit = _amount_unit(catalog, root_id)
        elif kind == "duration":
            unit = "秒"
        else:
            unit = "次"
        today_phrase = _metric_phrase(kind, today_value, unit if kind != "duration" else "", approx=False)
        usual_phrase = _metric_phrase(kind, usual_value, unit if kind != "duration" else "", approx=True)
        direction = "多" if high else "少"
        alerts.append(
            {
                "level": 2 if high else 1,
                "eventId": root_id,
                "code": "progress_high" if high else "progress_low",
                "message": (
                    f"{clock}，{title}今天到现在 {today_phrase}，"
                    f"往常这个点{usual_phrase}，比平时{direction}一些，可以留意一下。"
                ),
                "judgedAt": int(judged_at),
                "metricKind": kind,
                "todayValue": float(_round_int(today_value) if kind != "duration" else _round_int(today_value)),
                "usualValue": float(usual_value),
                "unit": unit,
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
