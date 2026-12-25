"""
结构化节律告警

业务说明：
推理根据预测窗与历史偏差产出 level/eventId/code/message，按 level 降序可排序。
"""

from __future__ import annotations

import time
from typing import Any, Dict, List


def build_alerts(events: List[Dict[str, Any]], now: int | None = None) -> List[Dict[str, Any]]:
    now_ts = int(now if now is not None else time.time())
    alerts: List[Dict[str, Any]] = []
    for item in events:
        eid = int(item.get("eventId") or 0)
        next_at = int(item.get("nextAt") or 0)
        last_start = int(item.get("lastStart") or 0)
        median = int(item.get("medianSec") or 0)
        title = str(item.get("title") or f"事件{eid}").strip()
        if eid <= 0 or next_at <= 0:
            continue
        if now_ts > next_at:
            alerts.append(
                {
                    "level": 3,
                    "eventId": eid,
                    "code": "overdue",
                    "message": f"{title}已超过预计时刻",
                }
            )
        if last_start > 0 and median > 0:
            elapsed = now_ts - last_start
            if elapsed > int(median * 1.5) and now_ts <= next_at:
                alerts.append(
                    {
                        "level": 2,
                        "eventId": eid,
                        "code": "long_gap",
                        "message": f"{title}间隔明显长于近期节律",
                    }
                )
            elif elapsed > 0 and median > 0 and elapsed < int(median * 0.4):
                alerts.append(
                    {
                        "level": 1,
                        "eventId": eid,
                        "code": "short_gap",
                        "message": f"{title}间隔明显短于近期节律",
                    }
                )
    alerts.sort(key=lambda a: (-int(a.get("level") or 0), int(a.get("eventId") or 0)))
    return alerts
