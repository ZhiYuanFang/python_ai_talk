"""
混合非预约样本窗口

业务说明：
学习不再按预测桶切开。去掉预约后按发生时刻排列。
门槛从新到旧凑满 30 条即可停；首训/重建最多取近 100 条。
新增路径只拉尚未学习的记录，不按 100 条硬裁。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Tuple

from prediction.catalog import EventCatalog
from prediction.history_client import (
    _int_field,
    iter_history_pages,
)
from prediction.settings import FIRST_TRAIN_WINDOW, MIN_NON_APPT

logger = logging.getLogger(__name__)


def _start_time(row: Dict[str, Any]) -> int:
    return _int_field(row, "startTime", "start_time")


def _end_time(row: Dict[str, Any]) -> int:
    return _int_field(row, "endTime", "end_time")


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


def collect_recent_non_appointment(
    device_no: str,
    catalog: EventCatalog,
    *,
    limit: int,
    stop_at: int | None = None,
) -> Tuple[List[Dict[str, Any]], int, int]:
    """
    从新到旧翻页，收集非预约，最多 limit 条。

    返回 (新到旧窗口, 已见到的非预约条数, 拉取页数)。
    stop_at 用于门槛：凑满即可停，不必为精确合计拉完全量。
    """
    cap = max(1, int(limit))
    halt = int(stop_at) if stop_at is not None else cap
    newest: List[Dict[str, Any]] = []
    pages = 0
    for page_rows in iter_history_pages(device_no):
        pages += 1
        for row in page_rows:
            if not is_non_appointment_row(row, catalog):
                continue
            newest.append(row)
            if len(newest) >= cap and len(newest) >= halt:
                newest = sort_mixed_newest_first(newest)[:cap]
                logger.info(
                    "混合非预约窗口 deviceNoLen=%d n=%d pages=%d cap=%d",
                    len(device_no),
                    len(newest),
                    pages,
                    cap,
                )
                return newest, len(newest), pages
    newest = sort_mixed_newest_first(newest)[:cap]
    logger.info(
        "混合非预约窗口耗尽 deviceNoLen=%d n=%d pages=%d",
        len(device_no),
        len(newest),
        pages,
    )
    return newest, len(newest), pages


def count_non_appointment_gate(
    device_no: str,
    catalog: EventCatalog,
) -> Tuple[int, int]:
    """凑满 MIN_NON_APPT 即停。返回 (见到的非预约数, 页数)。"""
    _rows, count, pages = collect_recent_non_appointment(
        device_no,
        catalog,
        limit=MIN_NON_APPT,
        stop_at=MIN_NON_APPT,
    )
    return count, pages


def fetch_train_window(
    device_no: str,
    catalog: EventCatalog,
) -> Tuple[List[Dict[str, Any]], int, int]:
    """首训/重建：最近最多 100 条混合非预约，返回新到旧。"""
    return collect_recent_non_appointment(
        device_no,
        catalog,
        limit=FIRST_TRAIN_WINDOW,
        stop_at=FIRST_TRAIN_WINDOW,
    )


def fetch_unseen_non_appointment(
    device_no: str,
    catalog: EventCatalog,
    last_learned_history_id: int,
) -> Tuple[List[Dict[str, Any]], int]:
    """
    新增路径：只拉 historyId 大于已学最大 id 的非预约。

    列表按 id 倒序，见到已学 id 即停。返回 (新到旧未见记录, 页数)。
    """
    last_id = int(last_learned_history_id or 0)
    unseen: List[Dict[str, Any]] = []
    pages = 0
    for page_rows in iter_history_pages(device_no):
        pages += 1
        stop = False
        for row in page_rows:
            hid = _history_id(row)
            if last_id > 0 and hid > 0 and hid <= last_id:
                stop = True
                break
            if not is_non_appointment_row(row, catalog):
                continue
            unseen.append(row)
        if stop:
            break
    unseen = sort_mixed_newest_first(unseen)
    logger.info(
        "未见非预约 deviceNoLen=%d n=%d pages=%d lastId=%d",
        len(device_no),
        len(unseen),
        pages,
        last_id,
    )
    return unseen, pages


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
    """兼容旧调用：最近最多 100 条混合非预约，新到旧。"""
    rows, count, _pages = fetch_train_window(device_no, catalog)
    return rows, count
