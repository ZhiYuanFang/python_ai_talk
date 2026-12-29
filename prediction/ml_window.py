"""
Pro/ML 专用 Redis 历史窗只读

业务说明：
键与 Go cachekit.PredictMlHistoryKey 一致。Python 只 GET，不写窗、不落本地历史副本。
窗缺失或无法解析时抛错，调用方返回失败或未就绪。
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List

from prediction.redis_store import get_client

logger = logging.getLogger(__name__)


class MlWindowError(RuntimeError):
    """ML 窗缺失或不可读。"""


def _normalize_segment(value: str) -> str:
    return str(value or "").strip().lower().replace(" ", "")


def ml_history_key(device_no: str) -> str:
    return f"voice:predict:mlhistory:{_normalize_segment(device_no)}"


def load_ml_history_window(device_no: str) -> List[Dict[str, Any]]:
    """读取宝宝 ML 窗。miss 或非列表 JSON 视为不可用。"""
    dn = str(device_no or "").strip()
    if not dn:
        raise ValueError("deviceNo 不能为空")
    key = ml_history_key(dn)
    try:
        raw = get_client().get(key)
    except Exception as exc:
        logger.warning("读取 ML 窗失败 deviceNoLen=%d err=%s", len(dn), exc)
        raise MlWindowError("ml_window_unreadable") from exc
    if raw is None or str(raw).strip() == "":
        raise MlWindowError("ml_window_missing")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise MlWindowError("ml_window_unreadable") from exc
    if not isinstance(data, list):
        raise MlWindowError("ml_window_unreadable")
    return [row for row in data if isinstance(row, dict)]
