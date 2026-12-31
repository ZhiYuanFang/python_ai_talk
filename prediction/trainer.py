"""
按宝宝树模型学习混合历史

业务说明：
一宝宝一份时刻头；用量头、用时头按叶子分开拟合，标签不再跨叶混尺度。
各叶用量、用时头仍使用同一套混合特征，能看见其它叶子最近已完成量。
用量、用时样本用该条开始前历史构造特征，不把本条自己的量写入 tape 或钉扎。
首训、维数闸重建、刷新重训与满 24 小时异步重训按当时窗口批量 fit，不再逐条 partial_fit。
时刻与用时按小时学习，推理再乘回秒；用量保持 ml。
时刻头在该叶自己发生时取样，并在两次发生之间的其它混合记录上补中间样本。
中间样本查询锚仍为该叶上次开始，历史含这条中间记录，标签仍是下一次开始减上次开始。
推理查询锚为该叶上次开始；过点后仍给出该点，直到该叶再次记下。
完整推理后再对特征窗抽掉一条重推，给叶子出口补预测原因。
下一次用时与用量按该叶预测 nextAt 取特征，与训练时的开始钟点对齐。
特征含最近 32 条混合事件的 id、用量、用时、钟点，以及查询锚时刻。
不再构造夜间维，也不按 mergePredict 并桶。
各用量、用时叶子最近一次已完成量钉在向量末尾，所有查询叶子共用。
禁止调用亲和算法，禁止 torch。
"""

from __future__ import annotations

import bisect
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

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
from prediction.settings import FEATURE_TAPE, MODEL_VERSION
from prediction.time_units import (
    is_duration_seconds,
    is_unix_seconds,
    round_expect_amount_half_up,
)

logger = logging.getLogger(__name__)

# 固定东八区，避免 Windows 缺 tzdata 时 ZoneInfo 失败
_SHANGHAI = timezone(timedelta(hours=8))
_SLOT = 7
# 时刻/用时标签按小时学习，出口仍用秒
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


def _is_pin_leaf(eid: int, catalog: EventCatalog) -> bool:
    """非预约事件才可能钉最近用量或用时。"""
    if eid <= 0 or catalog.is_appointment(eid):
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
    pin_ids: Optional[List[int]] = None,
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
    ids = list(pin_ids) if pin_ids is not None else pin_leaf_ids(catalog, history_oldest_first)
    for eid in ids:
        feats.append(float(last_amt.get(eid) or 0.0) / 200.0)
        feats.append(float(last_dur.get(eid) or 0.0) / 3600.0)
    return feats


def feature_dim(catalog: EventCatalog, history_oldest_first: List[Dict[str, Any]]) -> int:
    """当前目录与窗口下的特征向量长度。"""
    dummy = build_features(history_oldest_first, catalog, 1, 0)
    return int(dummy.shape[1])


def _new_regressor(n_samples: int) -> HistGradientBoostingRegressor:
    # 小样本时降低叶最小样本数，避免 30 条窗拟合失败。
    leaf = 1 if int(n_samples) < 8 else 2
    return HistGradientBoostingRegressor(
        max_depth=6,
        max_iter=100,
        min_samples_leaf=leaf,
        learning_rate=0.08,
        random_state=0,
    )


def _empty_head(scale: float) -> Dict[str, Any]:
    return {"regressor": None, "fitted": False, "n": 0, "scale": float(scale)}


def new_online_model() -> Dict[str, Any]:
    return {
        "version": MODEL_VERSION,
        "nextAt": _empty_head(_HOUR_SCALE),
        "durationByLeaf": {},
        "amountByLeaf": {},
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
        and isinstance(model.get("durationByLeaf"), dict)
        and isinstance(model.get("amountByLeaf"), dict)
    )


def leaf_head(model: Dict[str, Any], kind: str, leaf_id: int) -> Dict[str, Any]:
    """按叶取用量或用时头；缺项视为未拟合。"""
    bucket = model.get(kind) if isinstance(model, dict) else None
    if not isinstance(bucket, dict):
        return {}
    head = bucket.get(str(int(leaf_id or 0)))
    return head if isinstance(head, dict) else {}


def sum_leaf_head_n(model: Dict[str, Any], kind: str) -> int:
    """各叶对应头的样本数之和，供运维计数。"""
    bucket = model.get(kind) if isinstance(model, dict) else None
    if not isinstance(bucket, dict):
        return 0
    total = 0
    for head in bucket.values():
        if not isinstance(head, dict):
            continue
        try:
            total += max(0, int(head.get("n") or 0))
        except (TypeError, ValueError):
            continue
    return total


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
    """叶子上次发生时刻若已是 unix 秒则沿用，否则视为没有上次。"""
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


def _leaf_key(event_id: int) -> int:
    """学习与叶子推理身份就是记录自身事件 id。"""
    return int(event_id or 0)


def build_features(
    history_oldest_first: List[Dict[str, Any]],
    catalog: EventCatalog,
    leaf_id: int,
    query_at: int = 0,
    pin_ids: Optional[List[int]] = None,
) -> np.ndarray:
    """最近 FEATURE_TAPE 条混合事件 + 查询叶子 id + 查询时刻 + 各叶最近用量用时。"""
    tape = int(FEATURE_TAPE) if int(FEATURE_TAPE) > 0 else 32
    tail = history_oldest_first[-tape:]
    pad = tape - len(tail)
    feats: List[float] = []
    prev_start = 0
    for _ in range(pad):
        feats.extend([0.0] * _SLOT)
    for row in tail:
        feats.extend(_slot_features(row, prev_start, catalog))
        prev_start = _start_time(row) or prev_start
    feats.append(float(leaf_id) / 10000.0)
    last_gap = 0.0
    starts = [
        _start_time(r)
        for r in history_oldest_first
        if _leaf_key(_event_id(r)) == int(leaf_id) and _start_time(r) > 0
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
    # 各用量/用时叶最近已完成量再追加，所有查询叶子共用。
    # 抽掉一条再推理时钉扎叶子集合跟完整窗对齐，避免特征长度漂移。
    feats.extend(_pinned_recent_features(history_oldest_first, catalog, pin_ids=pin_ids))
    return np.array([feats], dtype=float)


def _head_scale(head: Dict[str, Any]) -> float:
    try:
        scale = float(head.get("scale") or 1.0)
    except (TypeError, ValueError):
        scale = 1.0
    return scale if scale > 0 else 1.0


def _fit_head_batch(head: Dict[str, Any], xs: List[np.ndarray], ys: List[float]) -> None:
    """用窗口内收集到的样本批量拟合一头。"""
    if len(xs) < 2 or len(xs) != len(ys):
        head["fitted"] = False
        head["n"] = 0
        head["regressor"] = None
        return
    scale = _head_scale(head)
    x = np.vstack(xs)
    y = np.array([float(v) / scale for v in ys], dtype=float)
    try:
        model = _new_regressor(len(xs))
        model.fit(x, y)
        head["regressor"] = model
        head["fitted"] = True
        head["n"] = len(xs)
    except Exception as exc:
        logger.warning("树模型头拟合失败: %s", exc)
        head["regressor"] = None
        head["fitted"] = False
        head["n"] = 0


def _predict_head(head: Dict[str, Any], x: np.ndarray) -> Optional[float]:
    if not head.get("fitted") or head.get("regressor") is None:
        return None
    try:
        pred = float(head["regressor"].predict(x)[0]) * _head_scale(head)
        if pred > 0:
            return pred
    except Exception as exc:
        logger.warning("树模型头推理失败: %s", exc)
    return None


def _remember_gap(model: Dict[str, Any], leaf_id: int, gap: float) -> None:
    gaps = model.setdefault("bucketGaps", {})
    key = str(leaf_id)
    arr = list(gaps.get(key) or [])
    arr.append(float(gap))
    gaps[key] = arr[-20:]


def _starts_by_leaf(ordered: List[Dict[str, Any]]) -> Dict[int, List[int]]:
    """每个叶子按时间正序的发生时刻，供回看下一次真实发生。"""
    out: Dict[int, List[int]] = {}
    for row in ordered:
        leaf_id = _leaf_key(_event_id(row))
        start = _start_time(row)
        if leaf_id <= 0 or not is_unix_seconds(start):
            continue
        out.setdefault(leaf_id, []).append(start)
    return out


def _next_start_after(starts: List[int], query_at: int) -> int:
    """查询锚之后该叶下一次真实发生；没有则 0。"""
    if not starts or query_at <= 0:
        return 0
    idx = bisect.bisect_right(starts, int(query_at))
    if idx >= len(starts):
        return 0
    return int(starts[idx])


def _last_start_before(starts: List[int], ts: int) -> int:
    """该叶在 ts 之前最近一次开始；没有则 0。"""
    if not starts or ts <= 0:
        return 0
    idx = bisect.bisect_left(starts, int(ts))
    if idx <= 0:
        return 0
    return int(starts[idx - 1])


def _collect_remaining_samples(
    history_including_now: List[Dict[str, Any]],
    catalog: EventCatalog,
    leaf_id: int,
    query_at: int,
    starts_by_leaf: Dict[int, List[int]],
    next_x: List[np.ndarray],
    next_y: List[float],
) -> None:
    """
    收集一条剩余时间样本。

    查询锚为该叶上次开始；标签是下一次真实 startTime 减该锚。
    自己开始时历史含本行；中间样本历史含之后的其它记录，查询锚仍钉上次开始。
    """
    if leaf_id <= 0 or not is_unix_seconds(query_at):
        return
    if catalog.is_appointment(leaf_id) or catalog.is_appointment(catalog.root_id(leaf_id)):
        return
    starts = starts_by_leaf.get(leaf_id) or []
    next_start = _next_start_after(starts, query_at)
    if next_start <= query_at:
        return
    remaining = float(next_start - query_at)
    if not is_duration_seconds(int(remaining)):
        return
    x = build_features(history_including_now, catalog, leaf_id, query_at)
    next_x.append(x[0])
    next_y.append(remaining)


def _collect_intermediate_remaining_samples(
    history_including_now: List[Dict[str, Any]],
    catalog: EventCatalog,
    current_leaf: int,
    event_at: int,
    starts_by_leaf: Dict[int, List[int]],
    next_x: List[np.ndarray],
    next_y: List[float],
) -> None:
    """
    当前行是其它叶时，给已有上次开始的叶子补中间时刻样本。

    查询锚仍为该叶上次开始，不用这条中间记录自己的发生时刻。
    该叶自己被记下时不走这里，避免和自己开始的样本重复。
    """
    if event_at <= 0:
        return
    for leaf_id, starts in starts_by_leaf.items():
        if int(leaf_id) == int(current_leaf):
            continue
        last_start = _last_start_before(starts, event_at)
        if last_start <= 0 or event_at <= last_start:
            continue
        # 标签仍是下一次开始减上次开始；已过时长因查询锚等于上次开始而为 0。
        _collect_remaining_samples(
            history_including_now,
            catalog,
            int(leaf_id),
            last_start,
            starts_by_leaf,
            next_x,
            next_y,
        )


def _collect_record(
    model: Dict[str, Any],
    history_before: List[Dict[str, Any]],
    row: Dict[str, Any],
    catalog: EventCatalog,
    dur_samples: Dict[int, Tuple[List[np.ndarray], List[float]]],
    amt_samples: Dict[int, Tuple[List[np.ndarray], List[float]]],
) -> None:
    """
    收集一条非预约的用量/用时样本，并更新叶子上次发生与观察间隔。

    用量、用时特征只用该条开始前历史，不含本条自己的量。
    时刻头样本在写入本行后收集：自己开始一条，其它叶再补中间状态。这里只记告警用间隔。
    """
    eid = _event_id(row)
    start = _start_time(row)
    if eid <= 0 or not is_unix_seconds(start):
        return
    leaf_id = _leaf_key(eid)
    last_map = model.setdefault("lastStartByBucket", {})
    prev = normalize_prev_start(last_map.get(str(leaf_id)))
    hist = list(history_before)
    if prev > 0 and start > prev:
        gap = float(start - prev)
        # 观察间隔只给告警中位，不当作时刻头标签。
        if is_duration_seconds(int(gap)):
            _remember_gap(model, leaf_id, gap)
    etype = catalog.event_type(eid)
    dur = _duration_sec(row)
    amt = _event_number(row)
    if dur > 0 and etype != "one":
        # 开始前历史：本条用时尚未完成，不能写进 tape 或钉扎。
        x = build_features(hist, catalog, leaf_id, start)
        bucket = dur_samples.setdefault(leaf_id, ([], []))
        bucket[0].append(x[0])
        bucket[1].append(dur)
    if amt > 0 and etype not in ("time", "one"):
        x = build_features(hist, catalog, leaf_id, start)
        bucket = amt_samples.setdefault(leaf_id, ([], []))
        bucket[0].append(x[0])
        bucket[1].append(amt)
        unit = _event_unit(row) or catalog.unit(eid)
        if unit:
            model.setdefault("units", {})[str(eid)] = unit
    last_map[str(leaf_id)] = start
    hid = _history_id(row)
    if hid > int(model.get("lastHistoryId") or 0):
        model["lastHistoryId"] = hid
    if start > int(model.get("lastStartTime") or 0):
        model["lastStartTime"] = start
    model["featureDim"] = feature_dim(catalog, hist + [row])


def fit_online_model(
    rows_newest_first: List[Dict[str, Any]],
    catalog: EventCatalog,
) -> Dict[str, Any]:
    """用混合窗口按时间正序收集样本，再批量拟合树模型。"""
    model = new_online_model()
    ordered = sort_mixed_oldest_first(rows_newest_first)
    history: List[Dict[str, Any]] = []
    next_x: List[np.ndarray] = []
    next_y: List[float] = []
    dur_samples: Dict[int, Tuple[List[np.ndarray], List[float]]] = {}
    amt_samples: Dict[int, Tuple[List[np.ndarray], List[float]]] = {}
    starts_by_leaf = _starts_by_leaf(ordered)
    for row in ordered:
        _collect_record(
            model,
            history,
            row,
            catalog,
            dur_samples,
            amt_samples,
        )
        history.append(row)
        # 自己开始时钉该条开始；随后给其它已发生叶补中间样本，查询锚仍是它们的上次开始。
        query_at = _start_time(row)
        current_leaf = _leaf_key(_event_id(row))
        _collect_remaining_samples(
            history,
            catalog,
            current_leaf,
            query_at,
            starts_by_leaf,
            next_x,
            next_y,
        )
        _collect_intermediate_remaining_samples(
            history,
            catalog,
            current_leaf,
            query_at,
            starts_by_leaf,
            next_x,
            next_y,
        )
    _fit_head_batch(model["nextAt"], next_x, next_y)
    duration_by_leaf: Dict[str, Any] = {}
    for leaf_id, (xs, ys) in dur_samples.items():
        head = _empty_head(_HOUR_SCALE)
        _fit_head_batch(head, xs, ys)
        duration_by_leaf[str(leaf_id)] = head
    amount_by_leaf: Dict[str, Any] = {}
    for leaf_id, (xs, ys) in amt_samples.items():
        head = _empty_head(_AMOUNT_SCALE)
        _fit_head_batch(head, xs, ys)
        amount_by_leaf[str(leaf_id)] = head
    model["durationByLeaf"] = duration_by_leaf
    model["amountByLeaf"] = amount_by_leaf
    model["featureDim"] = feature_dim(catalog, history)
    logger.info(
        "首训/重建完成 n=%d nextAtN=%d durationN=%d amountN=%d lastId=%d",
        len(ordered),
        int(model["nextAt"].get("n") or 0),
        sum_leaf_head_n(model, "durationByLeaf"),
        sum_leaf_head_n(model, "amountByLeaf"),
        int(model.get("lastHistoryId") or 0),
    )
    return model


def _median_gap(model: Dict[str, Any], leaf_id: int) -> int:
    arr = list((model.get("bucketGaps") or {}).get(str(leaf_id)) or [])
    if not arr:
        return 0
    return int(round(float(np.median(np.array(arr, dtype=float)))))


def _attach_expect(
    item: Dict[str, Any],
    model: Dict[str, Any],
    catalog: EventCatalog,
    ordered: List[Dict[str, Any]],
    leaf_id: int,
    next_at: int,
    pin_ids: Optional[List[int]] = None,
) -> None:
    """按叶子类型挂用量或用时 expect。下一次用量与用时都按预测开始时刻取特征。"""
    etype = catalog.event_type(leaf_id)
    query_at = int(next_at or 0)
    if etype == "time" or (etype != "number" and etype != "one"):
        # 用时头按该次开始钟点训练，下一次用时必须对齐已预测的 nextAt。
        x_dur = build_features(ordered, catalog, leaf_id, query_at, pin_ids=pin_ids)
        dur = _predict_head(leaf_head(model, "durationByLeaf", leaf_id), x_dur)
        dur_sec = int(round(dur)) if dur and dur > 0 else 0
        if dur_sec > 0 and etype != "one" and is_duration_seconds(dur_sec):
            item["expectKind"] = "duration"
            item["expectDurationSec"] = dur_sec
    if "expectKind" not in item and etype != "time" and etype != "one":
        # 用量头同样对齐该次预测开始钟点。
        x_amt = build_features(ordered, catalog, leaf_id, query_at, pin_ids=pin_ids)
        amt = _predict_head(leaf_head(model, "amountByLeaf", leaf_id), x_amt)
        amt_i = round_expect_amount_half_up(amt)
        if amt_i > 0:
            item["expectKind"] = "amount"
            item["expectAmount"] = amt_i
            unit = str((model.get("units") or {}).get(str(leaf_id)) or catalog.unit(leaf_id) or "").strip()
            if unit:
                item["expectUnit"] = unit


def predict_leaf_duration(
    model: Dict[str, Any],
    rows_newest_first: List[Dict[str, Any]],
    catalog: EventCatalog,
    leaf_id: int,
    query_at: int,
    pin_ids: Optional[List[int]] = None,
) -> int:
    """进行中 ETA 用：给出该叶子的正用时秒，给不出则 0。"""
    if leaf_id <= 0:
        return 0
    ordered = sort_mixed_oldest_first(rows_newest_first)
    x_leaf = build_features(
        ordered,
        catalog,
        int(leaf_id),
        int(query_at or 0),
        pin_ids=pin_ids,
    )
    dur = _predict_head(leaf_head(model, "durationByLeaf", int(leaf_id)), x_leaf)
    dur_sec = int(round(dur)) if dur and dur > 0 else 0
    if dur_sec > 0 and is_duration_seconds(dur_sec):
        return dur_sec
    return 0


def _predict_leaf_item(
    model: Dict[str, Any],
    ordered: List[Dict[str, Any]],
    catalog: EventCatalog,
    leaf_id: int,
    last: Dict[str, Any],
    pin_ids: Optional[List[int]] = None,
) -> Optional[Dict[str, Any]]:
    last_start = _start_time(last)
    if not is_unix_seconds(last_start):
        return None
    # 查询锚钉在该叶上次开始，不再跟墙钟现在走。
    x = build_features(ordered, catalog, leaf_id, last_start, pin_ids=pin_ids)
    offset = _predict_head(model.get("nextAt") or {}, x)
    if offset is None:
        return None
    offset_sec = int(round(offset))
    if offset_sec <= 0:
        return None
    # 出口还原为 unix 秒；必须晚于该叶 lastStart。已过墙钟仍出口。
    next_at = last_start + offset_sec
    if next_at <= last_start or not is_unix_seconds(next_at):
        return None
    median = _median_gap(model, leaf_id)
    if median > 0 and not is_duration_seconds(median):
        median = 0
    item: Dict[str, Any] = {
        "eventId": leaf_id,
        "nextAt": next_at,
        "lastStart": last_start,
        "medianSec": median or (offset_sec if is_duration_seconds(offset_sec) else 0),
        "source": "online-ml",
    }
    _attach_expect(item, model, catalog, ordered, leaf_id, next_at, pin_ids=pin_ids)
    return item


def infer_online(
    model: Dict[str, Any],
    rows_newest_first: List[Dict[str, Any]],
    catalog: EventCatalog,
    now: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    按叶子分别推理并出口。

    每叶用自己的上次开始做查询锚。有子时每个能给出时刻的叶子各一条。
    每条保留叶子身份，并显式带 rootEventId。给不出晚于 lastStart 的时刻则省略该叶。
    now 仅保留调用兼容，时刻推理不再使用墙钟。
    """
    del now
    ordered = sort_mixed_oldest_first(rows_newest_first)
    last_row_by_leaf: Dict[int, Dict[str, Any]] = {}
    for row in ordered:
        leaf_id = _leaf_key(_event_id(row))
        if leaf_id > 0:
            last_row_by_leaf[leaf_id] = row
    events: List[Dict[str, Any]] = []
    for leaf_id, last in last_row_by_leaf.items():
        item = _predict_leaf_item(model, ordered, catalog, leaf_id, last)
        if not item:
            continue
        root_id = catalog.root_id(leaf_id) or leaf_id
        # 有子根只出叶子，不出根自己那一条。
        if catalog.has_children(root_id) and leaf_id == root_id:
            continue
        if catalog.has_children(leaf_id):
            continue
        out = dict(item)
        out["eventId"] = leaf_id
        out["rootEventId"] = root_id
        title = catalog.title(leaf_id)
        if title:
            out["title"] = title
        if leaf_id > 0:
            out["leafEventId"] = leaf_id
        try:
            from prediction.reason import attach_leaf_reason

            attach_leaf_reason(out, model, ordered, catalog, leaf_id)
        except Exception as exc:
            logger.warning("叶子预测原因计算失败 leaf=%d err=%s", leaf_id, exc)
        events.append(out)
    events.sort(key=lambda x: int(x.get("nextAt") or 0))
    return events
