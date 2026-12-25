"""
事件目录与预测出口桶

业务说明：
学习使用混合历史，不按桶切开。
出口仍对齐 Flutter predictionBucketKeyForEventId：
根 mergePredict=true 且确有直接子时并入根桶，否则按记录自身事件分桶。
预约事件不进在线模型。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Set

from prediction.history_client import _int_field, fetch_event_options

logger = logging.getLogger(__name__)


def _flag(item: Dict[str, Any], *keys: str) -> bool:
    for key in keys:
        if key not in item or item[key] is None:
            continue
        val = item[key]
        if val is True or val == 1 or str(val).lower() == "true":
            return True
    return False


def _name(item: Dict[str, Any]) -> str:
    for key in ("name", "eventName", "event_name"):
        text = str(item.get(key) or "").strip()
        if text:
            return text
    return ""


def _event_type(item: Dict[str, Any]) -> str:
    raw = str(item.get("eventType") or item.get("event_type") or "").strip().lower()
    if raw in ("number", "time", "one"):
        return raw
    return ""


class EventCatalog:
    """内存中的事件目录索引。"""

    def __init__(self, rows: List[Dict[str, Any]]):
        self.by_id: Dict[int, Dict[str, Any]] = {}
        self.children: Dict[int, List[int]] = {}
        for item in rows:
            eid = _int_field(item, "id", "eventId", "event_id")
            if eid <= 0:
                continue
            self.by_id[eid] = item
        for eid, item in self.by_id.items():
            pid = _int_field(item, "parentId", "parent_id")
            if pid > 0:
                self.children.setdefault(pid, []).append(eid)

    @classmethod
    def load(cls) -> "EventCatalog":
        rows = fetch_event_options()
        cat = cls(rows)
        merge_roots = [eid for eid in cat.by_id if cat.is_merge_root(eid)]
        logger.info(
            "事件目录已加载 events=%d mergeRoots=%d parentLinks=%d",
            len(cat.by_id),
            len(merge_roots),
            sum(len(v) for v in cat.children.values()),
        )
        return cat

    def get(self, event_id: int) -> Optional[Dict[str, Any]]:
        return self.by_id.get(int(event_id or 0))

    def parent_id(self, event_id: int) -> int:
        item = self.get(event_id)
        if not item:
            return 0
        return _int_field(item, "parentId", "parent_id")

    def root_id(self, event_id: int) -> int:
        cur = int(event_id or 0)
        seen: Set[int] = set()
        while cur > 0 and cur not in seen:
            seen.add(cur)
            pid = self.parent_id(cur)
            if pid <= 0:
                return cur
            cur = pid
        return int(event_id or 0)

    def has_children(self, event_id: int) -> bool:
        return bool(self.children.get(int(event_id or 0)))

    def is_appointment(self, event_id: int) -> bool:
        item = self.get(event_id)
        if not item:
            return False
        return _flag(item, "isAppointment", "is_appointment")

    def is_merge_root(self, event_id: int) -> bool:
        """根且 mergePredict=true 且确有直接子。"""
        eid = int(event_id or 0)
        item = self.get(eid)
        if not item:
            return False
        if self.parent_id(eid) > 0:
            return False
        if not _flag(item, "mergePredict", "merge_predict"):
            return False
        return self.has_children(eid)

    def bucket_key(self, event_id: int) -> int:
        """合并根→根 id；否则记录自身事件 id。目录缺失时不并桶。"""
        eid = int(event_id or 0)
        if eid <= 0:
            return 0
        if eid not in self.by_id:
            logger.warning("目录缺少事件 id=%d，按自身分桶且不忽略合并配置", eid)
            return eid
        root = self.root_id(eid)
        if self.is_merge_root(root):
            return root
        return eid

    def event_type(self, event_id: int) -> str:
        item = self.get(event_id)
        if not item:
            return ""
        return _event_type(item)

    def title(self, event_id: int) -> str:
        item = self.get(event_id)
        if not item:
            return ""
        return _name(item)

    def unit(self, event_id: int) -> str:
        item = self.get(event_id)
        if not item:
            return ""
        return str(item.get("unit") or "").strip()

    def parent_event_name(self, event_id: int) -> str:
        """有父时返回根权威名；根级为空。"""
        eid = int(event_id or 0)
        if self.parent_id(eid) <= 0:
            return ""
        root = self.root_id(eid)
        return self.title(root)

    def appointment_ids(self) -> Set[int]:
        return {eid for eid in self.by_id if self.is_appointment(eid)}
