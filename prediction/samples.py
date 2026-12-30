"""
混合非预约样本窗口

业务说明：
学习不再按预测桶切开。去掉预约后按发生时刻排列。
门槛从新到旧凑满 30 条即可停；首训/重建最多取近 1000 条。
训推样本只读 ML Redis 窗，不再翻页请求 history v2/list。
新增路径仍携带 Go 通知中的该条记录；当次特征按当时 ML 窗近 1000 条重算。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from prediction.catalog import EventCatalog
from prediction.history_client import _int_field
from prediction.ml_window import MlWindowError, load_ml_history_window
from prediction.settings import FIRST_TRAIN_WINDOW, MIN_NON_APPT
from prediction.time_units import normalize_unix_seconds

logger = logging.getLogger(__name__)


def _start_time(row: Dict[str, Any]) -> int:
    """读取开始时刻并归一为 unix 秒。无法归一视为 0。"""
    return normalize_unix_seconds(_int_field(row, "startTime", "start_time"))


def _end_time(row: Dict[str, Any]) -> int:
    """读取结束时刻并归一为 unix 秒。0 表示未结束；无法归一视为 0。"""
    raw = _int_field(row, "endTime", "end_time")
    if raw <= 0:
        return 0
    return normalize_unix_seconds(raw)


def _event_id(row: Dict[str, Any]) -> int:
    return _int_field(row, "eventId", "event_id")


def _history_id(row: Dict[str, Any]) -> int:
    return _int_field(row, "id", "historyId")


def _event_number(row: Dict[str, Any]) -> float:
    for key in ("eventNumber", "event_number"):
        if key in row and row[key] is not None:
            try:
                return float(row[key])
            except (TypeError, ValueError):
                continue
    return 0.0


def _event_unit(row: Dict[str, Any]) -> str:
    for key in ("eventUnit", "event_unit", "unit"):
        text = str(row.get(key) or "").strip()
        if text:
            return text
    return ""


def is_non_appointment_row(row: Dict[str, Any], catalog: EventCatalog) -> bool:
    """预约与无效行不进入学习或推理窗口。"""
    eid = _event_id(row)
    if eid <= 0 or _start_time(row) <= 0:
        return False
    if eid in catalog.appointment_ids() or catalog.is_appointment(catalog.root_id(eid)):
        return False
    return True


def sort_mixed_newest_first(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return sorted(rows, key=lambda r: (_start_time(r), _history_id(r)), reverse=True)


def sort_mixed_oldest_first(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return sorted(rows, key=lambda r: (_start_time(r), _history_id(r)))


def _window_non_appointment(
    device_no: str,
    catalog: EventCatalog,
) -> List[Dict[str, Any]]:
    rows = load_ml_history_window(device_no)
    newest = [row for row in rows if is_non_appointment_row(row, catalog)]
    return sort_mixed_newest_first(newest)


def collect_recent_non_appointment(
    device_no: str,
    catalog: EventCatalog,
    *,
    limit: int,
    stop_at: int | None = None,
) -> Tuple[List[Dict[str, Any]], int, int]:
    """
    从 ML 窗收集非预约，最多 limit 条。

    返回 (新到旧窗口, 已见到的非预约条数, 读取次数恒为 1)。
    """
    cap = max(1, int(limit))
    halt = int(stop_at) if stop_at is not None else cap
    newest = _window_non_appointment(device_no, catalog)
    if len(newest) >= halt:
        newest = newest[:cap]
        logger.info(
            "混合非预约窗口 deviceNoLen=%d n=%d cap=%d",
            len(device_no),
            len(newest),
            cap,
        )
        return newest, len(newest), 1
    newest = newest[:cap]
    logger.info(
        "混合非预约窗口耗尽 deviceNoLen=%d n=%d",
        len(device_no),
        len(newest),
    )
    return newest, len(newest), 1


def count_non_appointment_gate(
    device_no: str,
    catalog: EventCatalog,
) -> Tuple[int, int]:
    """凑满 MIN_NON_APPT 即停。返回 (见到的非预约数, 读取次数)。"""
    newest = _window_non_appointment(device_no, catalog)
    count = min(len(newest), MIN_NON_APPT) if len(newest) >= MIN_NON_APPT else len(newest)
    return count, 1


def fetch_train_window(
    device_no: str,
    catalog: EventCatalog,
) -> Tuple[List[Dict[str, Any]], int, int]:
    """首训/重建：窗内最近最多 1000 条混合非预约，返回新到旧。"""
    return collect_recent_non_appointment(
        device_no,
        catalog,
        limit=FIRST_TRAIN_WINDOW,
        stop_at=FIRST_TRAIN_WINDOW,
    )


def created_row_from_payload(
    *,
    history_id: int,
    event_id: int,
    event_number: float,
    start_time: int,
    end_time: int,
) -> Optional[Dict[str, Any]]:
    """把 deliver 新增载荷收成学习行。缺关键字段或时刻无法归一则不可用。"""
    start = normalize_unix_seconds(start_time)
    if int(history_id or 0) <= 0 or int(event_id or 0) <= 0 or start <= 0:
        return None
    end = 0
    if int(end_time or 0) > 0:
        end = normalize_unix_seconds(end_time)
    return {
        "id": int(history_id),
        "historyId": int(history_id),
        "eventId": int(event_id),
        "eventNumber": event_number,
        "startTime": start,
        "endTime": end,
    }


def sample_digest(window: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """训推样本摘要，供内部核对窗口，不含 Redis 写入。"""
    out: List[Dict[str, Any]] = []
    for row in window:
        out.append(
            {
                "historyId": _history_id(row),
                "eventId": _event_id(row),
                "startTime": _start_time(row),
            }
        )
    return out


def collect_non_appointment_rows(
    device_no: str,
    catalog: EventCatalog,
) -> Tuple[List[Dict[str, Any]], int]:
    """兼容旧调用：窗内最近最多 1000 条混合非预约，新到旧。"""
    rows, count, _pages = fetch_train_window(device_no, catalog)
    return rows, count


__all__ = [
    "MlWindowError",
    "collect_non_appointment_rows",
    "collect_recent_non_appointment",
    "count_non_appointment_gate",
    "created_row_from_payload",
    "fetch_train_window",
    "is_non_appointment_row",
    "sample_digest",
    "sort_mixed_newest_first",
    "sort_mixed_oldest_first",
]
