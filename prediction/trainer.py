"""
按宝宝在线学习混合历史

业务说明：
一宝宝一份 SGD 在线回归，时刻头与用量/用时头共用混合特征。
三头用 huber 损失，减轻混合尺度与偶发长间隔把权重训炸。
时刻与用时按小时学习，推理再乘回秒；用量保持 ml。
时刻头学习相对查询锚的下一次完整时刻，出口还原为 unix 秒。
特征含最近事件的 id、用量、用时，以及查询时刻，预测桶只作为查询与出口，不切开训练。
夜间维只作额外特征：按上海时区 20:00–6:00 打标，不过滤白天样本，推理时不人工加权。
各用量、用时叶子最近一次已完成量钉在向量末尾，所有预测桶共用，不因混合回看被挤出而丢失。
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
from prediction.time_units import is_duration_seconds, is_unix_seconds

logger = logging.getLogger(__name__)

# 固定东八区，避免 Windows 缺 tzdata 时 ZoneInfo 失败
_SHANGHAI = timezone(timedelta(hours=8))
_SLOT = 7
# 最近几次夜间用时摘要
_NIGHT_SLEEP_SLOTS = 3
# 每次夜间用时：开始钟点、用时小时、与前一次夜间用时间隔小时
_NIGHT_SLOT = 3
# 时刻/用时标签按小时学习，出口仍用秒
_HOUR_SCALE = 3600.0
_AMOUNT_SCALE = 1.0
# 夜间窗：上海时区 20:00（含）至次日 6:00（不含）
_NIGHT_START_HOUR = 20
_NIGHT_END_HOUR = 6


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


def _is_night_start(ts: int) -> bool:
    """开始时刻落在上海时区 20:00（含）至次日 6:00（不含）即为夜间。"""
    if int(ts or 0) <= 0:
        return False
    hour, _weekday = _hour_weekday(int(ts))
    return hour >= _NIGHT_START_HOUR or hour < _NIGHT_END_HOUR


def _night_amount_window_start(query_at: int) -> int:
    """查询时刻所属「最近一夜」的起点：当天或前一天 20:00。"""
    q = int(query_at or 0)
    if q <= 0:
        return 0
    dt = datetime.fromtimestamp(q, tz=_SHANGHAI)
    night_day = dt.date() if dt.hour >= _NIGHT_START_HOUR else (dt - timedelta(days=1)).date()
    start = datetime(
        night_day.year,
        night_day.month,
        night_day.day,
        _NIGHT_START_HOUR,
        0,
        0,
        tzinfo=_SHANGHAI,
    )
    return int(start.timestamp())


def _night_features(history_oldest_first: List[Dict[str, Any]], query_at: int) -> List[float]:
    """
    夜间维摘要。

    最近 3 次有正用时的夜间记录，外加最近一夜是否喂养、距最近夜间用时已过多久。
    缺项填 0，不因没有夜间样本失败。
    """
    night_durs: List[Dict[str, Any]] = []
    for row in history_oldest_first:
        start = _start_time(row)
        if start > 0 and _duration_sec(row) > 0 and _is_night_start(start):
            night_durs.append(row)
    recent = night_durs[-_NIGHT_SLEEP_SLOTS:]
    pad = _NIGHT_SLEEP_SLOTS - len(recent)
    feats: List[float] = [0.0] * (pad * _NIGHT_SLOT)
    for row in recent:
        start = _start_time(row)
        hour, _weekday = _hour_weekday(start)
        prev_gap = 0.0
        idx = next((i for i, item in enumerate(night_durs) if item is row), -1)
        if idx > 0:
            prev_start = _start_time(night_durs[idx - 1])
            if prev_start > 0 and start > prev_start:
                prev_gap = float(start - prev_start)
        feats.extend(
            [
                hour / 24.0,
                float(_duration_sec(row)) / 3600.0,
                prev_gap / 3600.0,
            ]
        )
    night_feed = 0.0
    window_start = _night_amount_window_start(query_at)
    if window_start > 0:
        for row in history_oldest_first:
            start = _start_time(row)
            if start >= window_start and _is_night_start(start) and _event_number(row) > 0:
                night_feed = 1.0
                break
    elapsed = 0.0
    if night_durs:
        last_start = _start_time(night_durs[-1])
        q = int(query_at or 0)
        if last_start > 0 and q > last_start:
            elapsed = float(q - last_start)
    feats.append(night_feed)
    feats.append(elapsed / 3600.0)
    return feats


def _is_pin_leaf(eid: int, catalog: EventCatalog) -> bool:
    """非预约、非合并根，才可能钉最近用量或用时。"""
    if eid <= 0 or catalog.is_appointment(eid) or catalog.is_merge_root(eid):
        return False
    return True


def pin_leaf_ids(
    catalog: EventCatalog,
    history_oldest_first: List[Dict[str, Any]],
) -> List[int]:
    """
    钉扎叶子：目录里的用量/用时叶，外加窗内实际出现过量的事件。

    按 eventId 升序，保证同一目录与窗口下特征维稳定。
    """
    ids = set()
    for eid in catalog.by_id:
        if not _is_pin_leaf(eid, catalog):
            continue
        if catalog.event_type(eid) in ("number", "time"):
            ids.add(int(eid))
    for row in history_oldest_first:
        eid = _event_id(row)
        if not _is_pin_leaf(eid, catalog):
            continue
        etype = catalog.event_type(eid)
        if etype == "one":
            continue
        if etype in ("number", "time") or _event_number(row) > 0 or _duration_sec(row) > 0:
            ids.add(eid)
    return sorted(ids)


def _pinned_recent_features(
    history_oldest_first: List[Dict[str, Any]],
    catalog: EventCatalog,
) -> List[float]:
    """每个钉扎叶子写最近正用量、最近已结束正用时；缺项填 0。"""
    last_amt: Dict[int, float] = {}
    last_dur: Dict[int, float] = {}
    for row in history_oldest_first:
        eid = _event_id(row)
        amt = _event_number(row)
        if amt > 0:
            last_amt[eid] = float(amt)
        dur = _duration_sec(row)
        if dur > 0:
            last_dur[eid] = float(dur)
    feats: List[float] = []
    for eid in pin_leaf_ids(catalog, history_oldest_first):
        feats.append(float(last_amt.get(eid) or 0.0) / 200.0)
        feats.append(float(last_dur.get(eid) or 0.0) / 3600.0)
    return feats


def feature_dim(catalog: EventCatalog, history_oldest_first: List[Dict[str, Any]]) -> int:
    """当前目录与窗口下的特征向量长度。"""
    dummy = build_features(history_oldest_first, catalog, 1, 0)
    return int(dummy.shape[1])


def _new_regressor() -> SGDRegressor:
    # huber 对长间隔标签更稳，仍支持逐条 partial_fit。
    return SGDRegressor(
        loss="huber",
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
        "nextAt": _empty_head(_HOUR_SCALE),
        "duration": _empty_head(_HOUR_SCALE),
        "amount": _empty_head(_AMOUNT_SCALE),
        "lastStartByBucket": {},
        "bucketGaps": {},
        "lastHistoryId": 0,
        "lastStartTime": 0,
        "units": {},
        "featureDim": 0,
    }


def is_online_model(model: Any) -> bool:
    return (
        isinstance(model, dict)
        and int(model.get("version") or 0) == int(MODEL_VERSION)
        and isinstance(model.get("nextAt"), dict)
    )


def model_feature_dim_matches(
    model: Any,
    catalog: EventCatalog,
    history_oldest_first: List[Dict[str, Any]],
) -> bool:
    """盘上特征长度须与当前目录/窗口向量一致。"""
    if not isinstance(model, dict):
        return False
    try:
        stored = int(model.get("featureDim") or 0)
    except (TypeError, ValueError):
        return False
    if stored <= 0:
        return False
    return stored == feature_dim(catalog, history_oldest_first)


def normalize_prev_start(raw: Any) -> int:
    """桶上次发生时刻若已是 unix 秒则沿用，否则视为没有上次。"""
    try:
        prev = int(raw or 0)
    except (TypeError, ValueError):
        return 0
    return prev if is_unix_seconds(prev) else 0


def model_times_are_seconds(model: Any) -> bool:
    """盘上模型的最后发生时刻与已存间隔必须是秒级量级。"""
    if not isinstance(model, dict):
        return False
    last_start = int(model.get("lastStartTime") or 0)
    if last_start > 0 and not is_unix_seconds(last_start):
        return False
    last_map = model.get("lastStartByBucket") or {}
    if isinstance(last_map, dict):
        for raw in last_map.values():
            try:
                prev = int(raw or 0)
            except (TypeError, ValueError):
                return False
            if prev > 0 and not is_unix_seconds(prev):
                return False
    gaps = model.get("bucketGaps") or {}
    if isinstance(gaps, dict):
        for arr in gaps.values():
            for raw in list(arr or []):
                try:
                    gap = int(round(float(raw)))
                except (TypeError, ValueError):
                    return False
                if gap > 0 and not is_duration_seconds(gap):
                    return False
    return True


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
    query_at: int = 0,
) -> np.ndarray:
    """最近 LOOKBACK 条混合事件 + 查询桶 id + 查询时刻 + 夜间维 + 各叶最近用量用时。"""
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
    q = int(query_at or 0)
    qh, qw = _hour_weekday(q) if q > 0 else (0.0, 0.0)
    feats.append(qh / 24.0)
    feats.append(qw / 7.0)
    elapsed = 0.0
    if starts and q > starts[-1]:
        elapsed = float(q - starts[-1])
    feats.append(elapsed / 3600.0)
    # 夜间维只追加，不替换混合回看，也不按夜间过滤样本。
    feats.extend(_night_features(history_oldest_first, q))
    # 各用量/用时叶最近已完成量再追加，所有预测桶共用。
    feats.extend(_pinned_recent_features(history_oldest_first, catalog))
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

    时刻标签在该桶再次出现时补齐：以上一次发生为查询锚，学习到下一次的相对完整时刻。
    用量/已结束用时到达时更新 expect 头。
    """
    eid = _event_id(row)
    start = _start_time(row)
    if eid <= 0 or not is_unix_seconds(start):
        return
    bucket_id = catalog.bucket_key(eid)
    last_map = model.setdefault("lastStartByBucket", {})
    prev = normalize_prev_start(last_map.get(str(bucket_id)))
    hist = list(history_before)
    if prev > 0 and start > prev:
        offset = float(start - prev)
        # 间隔必须是秒级时长，避免毫秒或爆炸值进入时刻标签。
        if is_duration_seconds(int(offset)):
            # 训练查询锚取上次发生时刻，标签是到下一次真实发生的相对秒。
            x = build_features(hist, catalog, bucket_id, prev)
            _fit_head(model["nextAt"], x, offset, first=not model["nextAt"].get("fitted"))
            _remember_gap(model, bucket_id, offset)
    after = hist + [row]
    # 用量/用时按叶子学习，合并根下的叶子量也进入 expect 头；出口阶段再决定是否挂 expect
    etype = catalog.event_type(eid)
    dur = _duration_sec(row)
    amt = _event_number(row)
    if dur > 0 and etype != "one":
        x = build_features(after, catalog, eid, start)
        _fit_head(model["duration"], x, dur, first=not model["duration"].get("fitted"))
    if amt > 0 and etype not in ("time", "one"):
        x = build_features(after, catalog, eid, start)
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
    model["featureDim"] = feature_dim(catalog, after)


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
    model["featureDim"] = feature_dim(catalog, history)
    logger.info(
        "首训/重建完成 n=%d nextAtN=%d durationN=%d amountN=%d lastId=%d",
        len(ordered),
        int(model["nextAt"].get("n") or 0),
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
    now: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """按今日桶出口推理。合并根不挂 expect；给不出未来时刻则省略该桶。"""
    import time

    query_at = int(now if now is not None else time.time())
    if not is_unix_seconds(query_at):
        return []
    ordered = sort_mixed_oldest_first(rows_newest_first)
    last_row_by_bucket: Dict[int, Dict[str, Any]] = {}
    for row in ordered:
        bid = catalog.bucket_key(_event_id(row))
        if bid > 0:
            last_row_by_bucket[bid] = row
    events: List[Dict[str, Any]] = []
    for bucket_id, last in last_row_by_bucket.items():
        last_start = _start_time(last)
        if not is_unix_seconds(last_start):
            continue
        x = build_features(ordered, catalog, bucket_id, query_at)
        offset = _predict_head(model.get("nextAt") or {}, x)
        if offset is None:
            continue
        offset_sec = int(round(offset))
        if offset_sec <= 0:
            continue
        # 出口还原为 unix 秒；必须仍晚于当前查询时刻，且与 lastStart 同量级。
        next_at = query_at + offset_sec
        if next_at <= query_at or not is_unix_seconds(next_at):
            continue
        median = _median_gap(model, bucket_id)
        if median > 0 and not is_duration_seconds(median):
            median = 0
        item: Dict[str, Any] = {
            "eventId": bucket_id,
            "nextAt": next_at,
            "lastStart": last_start,
            "medianSec": median or (offset_sec if is_duration_seconds(offset_sec) else 0),
            "source": "online-ml",
        }
        title = catalog.title(bucket_id)
        if title:
            item["title"] = title
        merge = catalog.is_merge_root(bucket_id)
        if not merge:
            etype = catalog.event_type(bucket_id)
            x_leaf = build_features(ordered, catalog, bucket_id, query_at)
            if etype == "time" or (etype != "number" and etype != "one"):
                dur = _predict_head(model.get("duration") or {}, x_leaf)
                dur_sec = int(round(dur)) if dur and dur > 0 else 0
                if dur_sec > 0 and etype != "one" and is_duration_seconds(dur_sec):
                    item["expectKind"] = "duration"
                    item["expectDurationSec"] = dur_sec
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
