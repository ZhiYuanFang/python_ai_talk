"""
事件目录与预测出口

业务说明：
学习使用混合历史，不按桶切开。
Pro 学习与叶子推理按记录自身事件 id，不再按 mergePredict 并桶。
出口按已发生叶子各给一条，结果保留叶子身份并填写 rootEventId。预约事件不进在线模型。
"""

from __future__ import annotations

import json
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
        logger.info(
            "事件目录已加载 events=%d parentLinks=%d",
            len(cat.by_id),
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

    def bucket_key(self, event_id: int) -> int:
        """Pro 学习身份：记录自身事件 id，不再按 mergePredict 并桶。"""
        eid = int(event_id or 0)
        if eid <= 0:
            return 0
        if eid not in self.by_id:
            logger.warning("目录缺少事件 id=%d，按自身事件学习", eid)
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

    def influence_event_ids(self, event_id: int) -> List[int]:
        """影响本事件的事件。缺字段或非法值视为空名单。"""
        item = self.get(event_id)
        if not item:
            return []
        raw = item.get("influenceEventIds")
        if raw is None:
            raw = item.get("influence_event_ids")
        if raw is None or raw == "":
            return []
        values: List[Any]
        if isinstance(raw, str):
            text = raw.strip()
            if not text:
                return []
            if text.startswith("["):
                try:
                    parsed = json.loads(text)
                except Exception:
                    return []
                values = parsed if isinstance(parsed, list) else []
            else:
                values = [p.strip() for p in text.split(",") if p.strip()]
        elif isinstance(raw, (list, tuple)):
            values = list(raw)
        else:
            return []
        out: List[int] = []
        seen: Set[int] = set()
        self_id = int(event_id or 0)
        for val in values:
            try:
                eid = int(val)
            except (TypeError, ValueError):
                continue
            if eid <= 0 or eid == self_id or eid in seen:
                continue
            seen.add(eid)
            out.append(eid)
        return out

    def visible_event_ids(self, leaf_id: int) -> Set[int]:
        """预测叶子可见集合：自身 + 影响本事件的事件。空名单只看自身。"""
        lid = int(leaf_id or 0)
        ids = set(self.influence_event_ids(lid))
        if lid > 0:
            ids.add(lid)
        return ids

    def event_visible_to_leaf(self, event_id: int, leaf_id: int) -> bool:
        return int(event_id or 0) in self.visible_event_ids(leaf_id)
