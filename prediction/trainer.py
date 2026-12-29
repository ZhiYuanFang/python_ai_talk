"""
按宝宝在线学习混合历史

业务说明：
一宝宝一份 SGD 在线回归，间隔头与用量/用时头共用混合特征。
间隔与用时按小时学习，推理再乘回秒；用量保持 ml。
特征含最近事件的 id、用量、用时，预测桶只作为查询与出口，不切开训练。
禁止调用亲和算法，禁止 torch。
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.linear_model import SGDRegressor

from prediction.catalog import EventCatalog
from prediction.samples import (
    _end_time,
    _event_id,
    _event_number,
    _event_unit,
    _history_id,
    _start_time,
    sort_mixed_oldest_first,
)
from prediction.settings import FEATURE_LOOKBACK, MODEL_VERSION

logger = logging.getLogger(__name__)

# 固定东八区，避免 Windows 缺 tzdata 时 ZoneInfo 失败
_SHANGHAI = timezone(timedelta(hours=8))
_SLOT = 7
# 间隔/用时标签按小时学习，出口仍用秒
_HOUR_SCALE = 3600.0
_AMOUNT_SCALE = 1.0


def _hour_weekday(ts: int) -> Tuple[float, float]:
    dt = datetime.fromtimestamp(int(ts), tz=_SHANGHAI)
    return float(dt.hour), float(dt.weekday())


def _duration_sec(row: Dict[str, Any]) -> float:
    if _event_number(row) != 0:
        return 0.0
    start = _start_time(row)
    end = _end_time(row)
    if start <= 0 or end <= start:
        return 0.0
    return float(end - start)


def _new_regressor() -> SGDRegressor:
    return SGDRegressor(
        loss="squared_error",
        penalty="l2",
        alpha=0.0001,
        learning_rate="invscaling",
        eta0=0.01,
        random_state=0,
    )


def _empty_head(scale: float) -> Dict[str, Any]:
    return {"regressor": _new_regressor(), "fitted": False, "n": 0, "scale": float(scale)}


def new_online_model() -> Dict[str, Any]:
    return {
        "version": MODEL_VERSION,
        "interval": _empty_head(_HOUR_SCALE),
        "duration": _empty_head(_HOUR_SCALE),
        "amount": _empty_head(_AMOUNT_SCALE),
        "lastStartByBucket": {},
        "bucketGaps": {},
        "lastHistoryId": 0,
        "lastStartTime": 0,
        "units": {},
    }


def is_online_model(model: Any) -> bool:
    return isinstance(model, dict) and int(model.get("version") or 0) == int(MODEL_VERSION)


def _slot_features(row: Optional[Dict[str, Any]], prev_start: int, catalog: EventCatalog) -> List[float]:
    if not row:
        return [0.0] * _SLOT
    eid = _event_id(row)
    start = _start_time(row)
    hour, weekday = _hour_weekday(start)
    gap = float(start - prev_start) if prev_start > 0 and start > prev_start else 0.0
    return [
        float(eid) / 10000.0,
        float(catalog.root_id(eid)) / 10000.0,
        float(_event_number(row)) / 200.0,
        float(_duration_sec(row)) / 3600.0,
        gap / 3600.0,
        hour / 24.0,
        weekday / 7.0,
    ]


def build_features(
    history_oldest_first: List[Dict[str, Any]],
    catalog: EventCatalog,
    bucket_id: int,
) -> np.ndarray:
    """最近 LOOKBACK 条混合事件 + 查询桶 id。"""
    tail = history_oldest_first[-FEATURE_LOOKBACK:]
    pad = FEATURE_LOOKBACK - len(tail)
    feats: List[float] = []
    prev_start = 0
    for _ in range(pad):
        feats.extend([0.0] * _SLOT)
    for row in tail:
        feats.extend(_slot_features(row, prev_start, catalog))
        prev_start = _start_time(row) or prev_start
    feats.append(float(bucket_id) / 10000.0)
    last_gap = 0.0
    starts = [
        _start_time(r)
        for r in history_oldest_first
        if catalog.bucket_key(_event_id(r)) == bucket_id and _start_time(r) > 0
    ]
    if len(starts) >= 2:
        last_gap = float(starts[-1] - starts[-2])
    feats.append(last_gap / 3600.0)
    return np.array([feats], dtype=float)


def _head_scale(head: Dict[str, Any]) -> float:
    try:
        scale = float(head.get("scale") or 1.0)
    except (TypeError, ValueError):
        scale = 1.0
    return scale if scale > 0 else 1.0


def _fit_head(head: Dict[str, Any], x: np.ndarray, y: float, *, first: bool) -> None:
    model: SGDRegressor = head["regressor"]
    scale = _head_scale(head)
    yy = np.array([float(y) / scale], dtype=float)
    try:
        model.partial_fit(x, yy)
        head["fitted"] = True
        head["n"] = int(head.get("n") or 0) + 1
    except Exception as exc:
        logger.warning("在线头更新失败: %s", exc)


def _predict_head(head: Dict[str, Any], x: np.ndarray) -> Optional[float]:
    if not head.get("fitted"):
        return None
    try:
        pred = float(head["regressor"].predict(x)[0]) * _head_scale(head)
        if pred > 0:
            return pred
    except Exception as exc:
        logger.warning("在线头推理失败: %s", exc)
    return None


def _remember_gap(model: Dict[str, Any], bucket_id: int, gap: float) -> None:
    gaps = model.setdefault("bucketGaps", {})
    key = str(bucket_id)
    arr = list(gaps.get(key) or [])
    arr.append(float(gap))
    gaps[key] = arr[-20:]


def learn_record(
    model: Dict[str, Any],
    history_before: List[Dict[str, Any]],
    row: Dict[str, Any],
    catalog: EventCatalog,
) -> None:
    """
    吸收一条非预约。

    间隔标签在该桶再次出现时补齐；用量/已结束用时到达时更新 expect 头。
    """
    eid = _event_id(row)
    start = _start_time(row)
    if eid <= 0 or start <= 0:
        return
    bucket_id = catalog.bucket_key(eid)
    last_map = model.setdefault("lastStartByBucket", {})
    prev = int(last_map.get(str(bucket_id)) or 0)
    hist = list(history_before)
    if prev > 0 and start > prev:
        gap = float(start - prev)
        x = build_features(hist, catalog, bucket_id)
        _fit_head(model["interval"], x, gap, first=not model["interval"].get("fitted"))
        _remember_gap(model, bucket_id, gap)
    after = hist + [row]
    # 用量/用时按叶子学习，合并根下的叶子量也进入 expect 头；出口阶段再决定是否挂 expect
    etype = catalog.event_type(eid)
    dur = _duration_sec(row)
    amt = _event_number(row)
    if dur > 0 and etype != "one":
        x = build_features(after, catalog, eid)
        _fit_head(model["duration"], x, dur, first=not model["duration"].get("fitted"))
    if amt > 0 and etype not in ("time", "one"):
        x = build_features(after, catalog, eid)
        _fit_head(model["amount"], x, amt, first=not model["amount"].get("fitted"))
        unit = _event_unit(row) or catalog.unit(eid)
        if unit:
            model.setdefault("units", {})[str(eid)] = unit
    last_map[str(bucket_id)] = start
    hid = _history_id(row)
    if hid > int(model.get("lastHistoryId") or 0):
        model["lastHistoryId"] = hid
    if start > int(model.get("lastStartTime") or 0):
        model["lastStartTime"] = start


def fit_online_model(
    rows_newest_first: List[Dict[str, Any]],
    catalog: EventCatalog,
) -> Dict[str, Any]:
    """用混合窗口按时间正序重建在线模型。"""
    model = new_online_model()
    ordered = sort_mixed_oldest_first(rows_newest_first)
    history: List[Dict[str, Any]] = []
    for row in ordered:
        learn_record(model, history, row, catalog)
        history.append(row)
    logger.info(
        "首训/重建完成 n=%d intervalN=%d durationN=%d amountN=%d lastId=%d",
        len(ordered),
        int(model["interval"].get("n") or 0),
        int(model["duration"].get("n") or 0),
        int(model["amount"].get("n") or 0),
        int(model.get("lastHistoryId") or 0),
    )
    return model


def _median_gap(model: Dict[str, Any], bucket_id: int) -> int:
    arr = list((model.get("bucketGaps") or {}).get(str(bucket_id)) or [])
    if not arr:
        return 0
    return int(round(float(np.median(np.array(arr, dtype=float)))))


def infer_online(
    model: Dict[str, Any],
    rows_newest_first: List[Dict[str, Any]],
    catalog: EventCatalog,
) -> List[Dict[str, Any]]:
    """按今日桶出口推理。合并根不挂 expect；给不出正间隔则省略该桶。"""
    ordered = sort_mixed_oldest_first(rows_newest_first)
    last_row_by_bucket: Dict[int, Dict[str, Any]] = {}
    for row in ordered:
        bid = catalog.bucket_key(_event_id(row))
        if bid > 0:
            last_row_by_bucket[bid] = row
    events: List[Dict[str, Any]] = []
    for bucket_id, last in last_row_by_bucket.items():
        last_start = _start_time(last)
        if last_start <= 0:
            continue
        x = build_features(ordered, catalog, bucket_id)
        gap = _predict_head(model.get("interval") or {}, x)
        if gap is None:
            continue
        interval_sec = int(round(gap))
        if interval_sec <= 0:
            continue
        item: Dict[str, Any] = {
            "eventId": bucket_id,
            "nextAt": last_start + interval_sec,
            "lastStart": last_start,
            "intervalSec": interval_sec,
            "medianSec": _median_gap(model, bucket_id) or interval_sec,
            "source": "online-ml",
        }
        title = catalog.title(bucket_id)
        if title:
            item["title"] = title
        merge = catalog.is_merge_root(bucket_id)
        if not merge:
            etype = catalog.event_type(bucket_id)
            x_leaf = build_features(ordered, catalog, bucket_id)
            if etype == "time" or (etype != "number" and etype != "one"):
                dur = _predict_head(model.get("duration") or {}, x_leaf)
                if dur and dur > 0 and etype != "one":
                    item["expectKind"] = "duration"
                    item["expectDurationSec"] = max(1, int(round(dur)))
            if "expectKind" not in item and etype != "time" and etype != "one":
                amt = _predict_head(model.get("amount") or {}, x_leaf)
                if amt and amt > 0:
                    item["expectKind"] = "amount"
                    item["expectAmount"] = float(amt)
                    unit = str((model.get("units") or {}).get(str(bucket_id)) or catalog.unit(bucket_id) or "").strip()
                    if unit:
                        item["expectUnit"] = unit
        events.append(item)
    events.sort(key=lambda x: int(x.get("nextAt") or 0))
    return events
