"""
按宝宝关闭推演根集合只读

业务说明：
键与 Go cachekit.PredictForecastOffKey 一致。Python 只 GET。
键缺失、无法解析或读取失败都视为全部开启，不得打断推理。
"""

from __future__ import annotations

import json
import logging
from typing import Any, Set

from prediction.catalog import EventCatalog
from prediction.redis_store import forecast_off_key, get_client

logger = logging.getLogger(__name__)


class ForecastOffError(RuntimeError):
    """关闭推演集合不可读。"""


def load_forecast_off_ids(device_no: str) -> Set[int]:
    """读取关闭根 eventId。miss、坏 JSON 或读取失败视为全开。"""
    dn = str(device_no or "").strip()
    if not dn:
        raise ValueError("deviceNo 不能为空")
    key = forecast_off_key(dn)
    try:
        raw = get_client().get(key)
    except Exception as exc:
        logger.warning("读取关闭推演集合失败，按全部开启 deviceNoLen=%d err=%s", len(dn), exc)
        return set()
    if raw is None or str(raw).strip() == "":
        return set()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("关闭推演集合无法解析，按全部开启 deviceNoLen=%d", len(dn))
        return set()
    if not isinstance(data, list):
        logger.warning("关闭推演集合不是数组，按全部开启 deviceNoLen=%d", len(dn))
        return set()
    out: Set[int] = set()
    for item in data:
        try:
            eid = int(item)
        except (TypeError, ValueError):
            continue
        if eid > 0:
            out.add(eid)
    return out


def event_forecast_closed(event_id: int, closed_roots: Set[int], catalog: EventCatalog) -> bool:
    """关闭根或其子桶视为关闭。目录缺失时只匹配自身 id。"""
    eid = int(event_id or 0)
    if eid <= 0 or not closed_roots:
        return False
    if eid in closed_roots:
        return True
    root = catalog.root_id(eid)
    return root > 0 and root in closed_roots


def filter_closed_forecast_items(
    items: list[dict[str, Any]],
    closed_roots: Set[int],
    catalog: EventCatalog,
) -> list[dict[str, Any]]:
    """从 pending/展示 events 去掉关闭根及其子桶。"""
    if not closed_roots:
        return list(items)
    out: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        root_id = int(item.get("rootEventId") or 0)
        eid = int(item.get("eventId") or 0)
        group_id = root_id if root_id > 0 else eid
        if event_forecast_closed(group_id, closed_roots, catalog):
            continue
        out.append(item)
    return out
