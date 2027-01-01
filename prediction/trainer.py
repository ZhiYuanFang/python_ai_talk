"""
按宝宝学习混合历史：时刻头用线性钟点回归，用量用时与进度头用树模型

业务说明：
时刻头、用量头、用时头都按叶子分开拟合，标签不再跨叶混尺度。
各叶用量、用时头按该叶可见集合构造特征；钉扎槽全局共用，不可见事件填 0。
用量、用时样本用该条开始前历史构造特征，不把本条自己的量写入 tape 或钉扎。
首训、维数闸重建、刷新重训与满 24 小时异步重训按当时窗口批量 fit，不再逐条 partial_fit。
用时按小时学习，推理再乘回秒；用量保持 ml。
时刻头标签是下一次真实开始相对固定原点的小时，出口直接还原为 unix 秒。
时刻头在该叶自己发生时取样，并在两次发生之间、对该叶可见的其它记录上补中间样本。
中间样本查询锚仍为该叶上次开始，历史含这条中间记录，标签仍是下一次完整时刻。
推理查询锚为该叶上次开始；过点不足 2 小时仍给出该点，满 2 小时且未超过 12 小时则改猜下一次，原猜点超过 12 小时则省略该叶。
非预约根下若有进行中用时，该根全部叶子都不给下次时刻。
特征含该叶可见事件最近 32 条的 id、用量、用时、开始钟点，以及查询锚钟点。
可见集合为该叶自身加上目录里「影响本事件的事件」；空名单只看自身。
进度头按根学习到某钟点的累计次数、用量或用时。
不再构造夜间维，也不按 mergePredict 并桶。
各用量、用时叶子最近一次已完成量钉在向量末尾，槽位全局共用，不可见事件填 0。
禁止调用亲和算法，禁止 torch。
"""

from __future__ import annotations

import bisect
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge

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
# 时刻编码原点：上海 2020-01-01 00:00。标签是相对该原点的小时，不是剩余秒。
_CLOCK_EPOCH = int(datetime(2020, 1, 1, tzinfo=_SHANGHAI).timestamp())
_SLOT = 7
# 用时标签按小时学习，出口仍用秒。时刻标签本身已是小时。
_HOUR_SCALE = 3600.0
_CLOCK_SCALE = 1.0
_AMOUNT_SCALE = 1.0
_PROGRESS_DAYS = 7
# 过点超过 12 小时的非预约叶不再出口；等于 now-12h 仍返回。
_STALE_OVERDUE_SEC = 12 * 3600
# 过点满 2 小时（含）视为不再补记，改猜后面那一次。
_SKIP_OVERDUE_SEC = 2 * 3600
# 12 小时窗内连续改猜的上限，防止时刻头不前进时死循环。
_MAX_OVERDUE_ROLLS = 48
# 推理期虚拟跳过行标记；不写 Redis，也不进训练。
_INFER_VIRTUAL_KEY = "_inferVirtual"


def _hour_weekday(ts: int) -> Tuple[float, float]:
    dt = datetime.fromtimestamp(int(ts), tz=_SHANGHAI)
    return float(dt.hour), float(dt.weekday())


def _clock_hours(ts: int) -> float:
    """unix 秒换成相对固定原点的小时。无效时刻返回 0。"""
    if not is_unix_seconds(ts):
        return 0.0
    return (int(ts) - int(_CLOCK_EPOCH)) / 3600.0


def _unix_from_clock_hours(hours: float) -> int:
    """相对原点的小时还原为 unix 秒。"""
    if hours <= 0:
        return 0
    return int(_CLOCK_EPOCH) + int(round(float(hours) * 3600.0))


def _shanghai_day_start(ts: int) -> int:
    """该时刻所在上海日历日的 0 点。"""
    dt = datetime.fromtimestamp(int(ts), tz=_SHANGHAI)
    return int(datetime(dt.year, dt.month, dt.day, tzinfo=_SHANGHAI).timestamp())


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
    leaf_id: int = 0,
) -> List[float]:
    """每个钉扎叶子写最近正用量、最近已结束正用时；不可见事件填 0。"""
    last_amt: Dict[int, float] = {}
    last_dur: Dict[int, float] = {}
    visible = catalog.visible_event_ids(leaf_id) if int(leaf_id or 0) > 0 else None
    for row in history_oldest_first:
        eid = _event_id(row)
        if visible is not None and eid not in visible:
            continue
        amt = _event_number(row)
        if amt > 0:
            last_amt[eid] = float(amt)
        dur = _duration_sec(row)
        if dur > 0:
            last_dur[eid] = float(dur)
    feats: List[float] = []
    ids = list(pin_ids) if pin_ids is not None else pin_leaf_ids(catalog, history_oldest_first)
    for eid in ids:
        if visible is not None and eid not in visible:
            feats.append(0.0)
            feats.append(0.0)
            continue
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
        "nextAtByLeaf": {},
        "durationByLeaf": {},
        "amountByLeaf": {},
        "progressCountByRoot": {},
        "progressAmountByRoot": {},
        "progressDurationByRoot": {},
        "lastStartByBucket": {},
        "lastHistoryId": 0,
        "lastStartTime": 0,
        "units": {},
        "featureDim": 0,
    }


def is_online_model(model: Any) -> bool:
    return (
        isinstance(model, dict)
        and int(model.get("version") or 0) == int(MODEL_VERSION)
        and isinstance(model.get("nextAtByLeaf"), dict)
        and isinstance(model.get("durationByLeaf"), dict)
        and isinstance(model.get("amountByLeaf"), dict)
        and isinstance(model.get("progressCountByRoot"), dict)
        and isinstance(model.get("progressAmountByRoot"), dict)
        and isinstance(model.get("progressDurationByRoot"), dict)
    )


def leaf_head(model: Dict[str, Any], kind: str, leaf_id: int) -> Dict[str, Any]:
    """按叶取时刻、用量或用时头；缺项视为未拟合。"""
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
    return True


def _slot_features(row: Optional[Dict[str, Any]], catalog: EventCatalog) -> List[float]:
    """一条记录自己的身份、量与开始钟点，不含与上一条的间隔。"""
    if not row:
        return [0.0] * _SLOT
    eid = _event_id(row)
    start = _start_time(row)
    hour, weekday = _hour_weekday(start) if is_unix_seconds(start) else (0.0, 0.0)
    return [
        float(eid) / 10000.0,
        float(catalog.root_id(eid)) / 10000.0,
        float(_event_number(row)) / 200.0,
        float(_duration_sec(row)) / 3600.0,
        hour / 24.0,
        weekday / 7.0,
        _clock_hours(start) / 1000.0,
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
    """最近 FEATURE_TAPE 条该叶可见事件 + 查询叶子 id + 查询时刻 + 可见钉扎量。"""
    tape = int(FEATURE_TAPE) if int(FEATURE_TAPE) > 0 else 32
    visible_hist = [
        row
        for row in history_oldest_first
        if catalog.event_visible_to_leaf(_event_id(row), leaf_id)
    ]
    tail = visible_hist[-tape:]
    pad = tape - len(tail)
    feats: List[float] = []
    for _ in range(pad):
        feats.extend([0.0] * _SLOT)
    for row in tail:
        feats.extend(_slot_features(row, catalog))
    feats.append(float(leaf_id) / 10000.0)
    q = int(query_at or 0)
    qh, qw = _hour_weekday(q) if is_unix_seconds(q) else (0.0, 0.0)
    feats.append(qh / 24.0)
    feats.append(qw / 7.0)
    feats.append(_clock_hours(q))
    # 钉扎槽仍按全局 pin id 排列，不可见事件填 0，避免特征维随名单变化。
    feats.extend(
        _pinned_recent_features(
            history_oldest_first, catalog, pin_ids=pin_ids, leaf_id=leaf_id
        )
    )
    return np.array([feats], dtype=float)


def _head_scale(head: Dict[str, Any]) -> float:
    try:
        scale = float(head.get("scale") or 1.0)
    except (TypeError, ValueError):
        scale = 1.0
    return scale if scale > 0 else 1.0


def _fit_clock_head(head: Dict[str, Any], xs: List[np.ndarray], ys: List[float]) -> None:
    """时刻头用可外推的线性回归，直接拟合相对原点的小时。"""
    if len(xs) < 2 or len(xs) != len(ys):
        head["fitted"] = False
        head["n"] = 0
        head["regressor"] = None
        return
    x = np.vstack(xs)
    y = np.array([float(v) for v in ys], dtype=float)
    try:
        model = Ridge(alpha=1.0, random_state=0)
        model.fit(x, y)
        head["regressor"] = model
        head["fitted"] = True
        head["n"] = len(xs)
        head["scale"] = _CLOCK_SCALE
    except Exception as exc:
        logger.warning("时刻头拟合失败: %s", exc)
        head["regressor"] = None
        head["fitted"] = False
        head["n"] = 0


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
    next_samples: Dict[int, Tuple[List[np.ndarray], List[float]]],
) -> None:
    """
    收集一条完整时刻样本，写入该叶自己的列表。

    查询锚为该叶上次开始；标签是下一次真实 startTime 相对固定原点的小时。
    自己开始时历史含本行；中间样本历史含之后的其它记录，查询锚仍钉上次开始。
    """
    if leaf_id <= 0 or not is_unix_seconds(query_at):
        return
    if catalog.is_appointment(leaf_id) or catalog.is_appointment(catalog.root_id(leaf_id)):
        return
    starts = starts_by_leaf.get(leaf_id) or []
    next_start = _next_start_after(starts, query_at)
    if next_start <= query_at or not is_unix_seconds(next_start):
        return
    hours = _clock_hours(next_start)
    if hours <= 0:
        return
    x = build_features(history_including_now, catalog, leaf_id, query_at)
    bucket = next_samples.setdefault(int(leaf_id), ([], []))
    bucket[0].append(x[0])
    bucket[1].append(hours)


def _collect_intermediate_remaining_samples(
    history_including_now: List[Dict[str, Any]],
    catalog: EventCatalog,
    current_leaf: int,
    event_at: int,
    starts_by_leaf: Dict[int, List[int]],
    next_samples: Dict[int, Tuple[List[np.ndarray], List[float]]],
) -> None:
    """
    当前行是其它叶时，给已有上次开始的叶子补中间时刻样本。

    查询锚仍为该叶上次开始，不用这条中间记录自己的发生时刻。
    该叶自己被记下时不走这里，避免和自己开始的样本重复。
    当前行对该叶不可见时不补中间样本。
    """
    if event_at <= 0:
        return
    for leaf_id, starts in starts_by_leaf.items():
        if int(leaf_id) == int(current_leaf):
            continue
        last_start = _last_start_before(starts, event_at)
        if last_start <= 0 or event_at <= last_start:
            continue
        if not catalog.event_visible_to_leaf(int(current_leaf), int(leaf_id)):
            continue
        # 标签仍是下一次完整时刻；查询锚仍钉该叶上次开始。
        _collect_remaining_samples(
            history_including_now,
            catalog,
            int(leaf_id),
            last_start,
            starts_by_leaf,
            next_samples,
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
    收集一条非预约的用量/用时样本，并更新叶子上次发生。

    用量、用时特征只用该条开始前历史，不含本条自己的量。
    时刻头样本在写入本行后收集：自己开始一条，其它叶再补中间状态。
    """
    eid = _event_id(row)
    start = _start_time(row)
    if eid <= 0 or not is_unix_seconds(start):
        return
    leaf_id = _leaf_key(eid)
    last_map = model.setdefault("lastStartByBucket", {})
    hist = list(history_before)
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


def _root_member_ids(catalog: EventCatalog, root_id: int) -> set:
    """根及其全部后代，供按根合计进度。"""
    ids = {int(root_id)}
    stack = list(catalog.children.get(int(root_id)) or [])
    while stack:
        child = int(stack.pop())
        if child in ids:
            continue
        ids.add(child)
        stack.extend(catalog.children.get(child) or [])
    return ids


def _roots_in_history(ordered: List[Dict[str, Any]], catalog: EventCatalog) -> List[int]:
    roots = set()
    for row in ordered:
        eid = _event_id(row)
        if eid <= 0:
            continue
        root = catalog.root_id(eid) or eid
        if root > 0 and not catalog.is_appointment(root):
            roots.add(int(root))
    return sorted(roots)


def progress_until(
    ordered: List[Dict[str, Any]],
    catalog: EventCatalog,
    root_id: int,
    window_start: int,
    window_end: int,
) -> Tuple[float, float, float]:
    """
    该根在 [window_start, window_end] 内已完成的次数、用量、用时。

    次数和用量按开始时刻落入窗口。用时只计与窗口重叠的已发生时段。
    进行中且无结束时刻时，用时计到 window_end。
    """
    if window_end <= window_start or root_id <= 0:
        return 0.0, 0.0, 0.0
    members = _root_member_ids(catalog, root_id)
    count = 0.0
    amount = 0.0
    duration = 0.0
    for row in ordered:
        eid = _event_id(row)
        if eid not in members:
            continue
        start = _start_time(row)
        if not is_unix_seconds(start):
            continue
        if window_start <= start <= window_end:
            count += 1.0
            amt = _event_number(row)
            if amt > 0:
                amount += float(amt)
        end = _end_time(row)
        if end <= 0 and catalog.event_type(eid) == "time":
            # 进行中的用时计到窗口右端；没有结束时刻的用量或一次性事件不记用时。
            end = int(window_end)
        if end > start:
            left = max(int(start), int(window_start))
            right = min(int(end), int(window_end))
            if right > left:
                duration += float(right - left)
    return count, amount, duration


def _closed_day_starts(ordered: List[Dict[str, Any]], today_start: int) -> List[int]:
    days = set()
    for row in ordered:
        start = _start_time(row)
        if not is_unix_seconds(start):
            continue
        day = _shanghai_day_start(start)
        if day > 0 and day < int(today_start):
            days.add(day)
    return sorted(days)


def _progress_feature_row(
    ordered: List[Dict[str, Any]],
    catalog: EventCatalog,
    root_id: int,
    day_start: int,
    offset_sec: int,
) -> Tuple[List[float], Tuple[float, float, float]]:
    """该日从 0 点到 offset 的进度特征，以及该日到该时刻的标签。"""
    offset = max(0, min(int(offset_sec), 86399))
    clock = int(day_start) + offset
    label = progress_until(ordered, catalog, root_id, day_start, clock)
    prior: List[float] = []
    for back in range(_PROGRESS_DAYS, 0, -1):
        prev_day = int(day_start) - back * 86400
        count, amount, duration = progress_until(
            ordered, catalog, root_id, prev_day, prev_day + offset
        )
        prior.extend([count / 20.0, amount / 2000.0, duration / 86400.0])
    hour, weekday = _hour_weekday(clock)
    feats = [float(root_id) / 10000.0, hour / 24.0, weekday / 7.0]
    feats.extend(prior)
    return feats, label


def _fit_progress_heads(model: Dict[str, Any], ordered: List[Dict[str, Any]], catalog: EventCatalog) -> None:
    """用今天之前的闭合日，按根学习到某小时的累计进度。"""
    if not ordered:
        return
    latest = max(_start_time(row) for row in ordered)
    if not is_unix_seconds(latest):
        return
    today = _shanghai_day_start(latest)
    days = _closed_day_starts(ordered, today)
    roots = _roots_in_history(ordered, catalog)
    count_x: Dict[int, List[np.ndarray]] = {}
    count_y: Dict[int, List[float]] = {}
    amt_x: Dict[int, List[np.ndarray]] = {}
    amt_y: Dict[int, List[float]] = {}
    dur_x: Dict[int, List[np.ndarray]] = {}
    dur_y: Dict[int, List[float]] = {}
    for day in days:
        for hour in range(24):
            for root_id in roots:
                feats, (count, amount, duration) = _progress_feature_row(
                    ordered, catalog, root_id, day, hour * 3600
                )
                row_x = np.array(feats, dtype=float)
                count_x.setdefault(root_id, []).append(row_x)
                count_y.setdefault(root_id, []).append(count)
                if amount > 0:
                    amt_x.setdefault(root_id, []).append(row_x)
                    amt_y.setdefault(root_id, []).append(amount)
                if duration > 0:
                    dur_x.setdefault(root_id, []).append(row_x)
                    dur_y.setdefault(root_id, []).append(duration)
    for root_id, xs in count_x.items():
        head = _empty_head(1.0)
        _fit_head_batch(head, xs, count_y[root_id])
        model["progressCountByRoot"][str(root_id)] = head
    for root_id, xs in amt_x.items():
        head = _empty_head(1.0)
        _fit_head_batch(head, xs, amt_y[root_id])
        model["progressAmountByRoot"][str(root_id)] = head
    for root_id, xs in dur_x.items():
        head = _empty_head(1.0)
        _fit_head_batch(head, xs, [v / 3600.0 for v in dur_y[root_id]])
        model["progressDurationByRoot"][str(root_id)] = head


def predict_usual_progress(
    model: Dict[str, Any],
    ordered: List[Dict[str, Any]],
    catalog: EventCatalog,
    root_id: int,
    judged_at: int,
) -> Tuple[float, float, float]:
    """模型给出该根在近 7 个闭合日、到 judged_at 同一小时的往常进度。"""
    if root_id <= 0 or not is_unix_seconds(judged_at):
        return 0.0, 0.0, 0.0
    day_start = _shanghai_day_start(judged_at)
    offset = int(judged_at) - int(day_start)
    feats, _label = _progress_feature_row(ordered, catalog, root_id, day_start, offset)
    x = np.array([feats], dtype=float)
    count = _predict_head(leaf_head(model, "progressCountByRoot", root_id), x) or 0.0
    amount = _predict_head(leaf_head(model, "progressAmountByRoot", root_id), x) or 0.0
    duration_hours = _predict_head(leaf_head(model, "progressDurationByRoot", root_id), x) or 0.0
    return float(count), float(amount), float(duration_hours) * 3600.0


def fit_online_model(
    rows_newest_first: List[Dict[str, Any]],
    catalog: EventCatalog,
) -> Dict[str, Any]:
    """用混合窗口按时间正序收集样本，再批量拟合树模型。"""
    model = new_online_model()
    ordered = sort_mixed_oldest_first(rows_newest_first)
    history: List[Dict[str, Any]] = []
    next_samples: Dict[int, Tuple[List[np.ndarray], List[float]]] = {}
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
            next_samples,
        )
        _collect_intermediate_remaining_samples(
            history,
            catalog,
            current_leaf,
            query_at,
            starts_by_leaf,
            next_samples,
        )
    next_at_by_leaf: Dict[str, Any] = {}
    for leaf_id, (xs, ys) in next_samples.items():
        head = _empty_head(_CLOCK_SCALE)
        _fit_clock_head(head, xs, ys)
        next_at_by_leaf[str(leaf_id)] = head
    model["nextAtByLeaf"] = next_at_by_leaf
    _fit_progress_heads(model, ordered, catalog)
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
        sum_leaf_head_n(model, "nextAtByLeaf"),
        sum_leaf_head_n(model, "durationByLeaf"),
        sum_leaf_head_n(model, "amountByLeaf"),
        int(model.get("lastHistoryId") or 0),
    )
    return model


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
    # 查询锚钉在该叶上次开始。该叶自己的时刻头直接给出下一次完整时刻。
    x = build_features(ordered, catalog, leaf_id, last_start, pin_ids=pin_ids)
    hours = _predict_head(leaf_head(model, "nextAtByLeaf", leaf_id), x)
    if hours is None:
        return None
    next_at = _unix_from_clock_hours(hours)
    if next_at <= last_start or not is_unix_seconds(next_at):
        return None
    item: Dict[str, Any] = {
        "eventId": leaf_id,
        "nextAt": next_at,
        "lastStart": last_start,
        "source": "online-ml",
    }
    _attach_expect(item, model, catalog, ordered, leaf_id, next_at, pin_ids=pin_ids)
    return item


def _infer_now(now: Optional[int]) -> int:
    """推理当下：调用方传入则用该 unix 秒，否则取当前墙钟。"""
    if now is not None:
        try:
            ts = int(now)
        except (TypeError, ValueError):
            ts = 0
        if is_unix_seconds(ts):
            return ts
    return int(datetime.now(tz=_SHANGHAI).timestamp())


def _stale_overdue_next_at(next_at: int, now: int) -> bool:
    """原猜点早于推理当下超过 12 小时则视为过期。等于 now-12h 不因这道闸省略。"""
    return int(next_at) < int(now) - _STALE_OVERDUE_SEC


def _skip_overdue_next_at(next_at: int, now: int) -> bool:
    """nextAt 已早于推理当下满 2 小时（含）则视为用户不再补记该点。"""
    return int(next_at) <= int(now) - _SKIP_OVERDUE_SEC


def _in_progress_root_ids(
    ordered: List[Dict[str, Any]],
    catalog: EventCatalog,
) -> set:
    """
    收集当前有进行中用时的非预约根。

    进行中指用量为 0 且结束时刻未设。预约根不纳入。
    """
    roots = set()
    for row in ordered:
        if is_infer_virtual_row(row):
            continue
        if _event_number(row) != 0:
            continue
        if _end_time(row) > 0:
            continue
        start = _start_time(row)
        if not is_unix_seconds(start):
            continue
        leaf_id = _leaf_key(_event_id(row))
        if leaf_id <= 0:
            continue
        root_id = catalog.root_id(leaf_id) or leaf_id
        if catalog.is_appointment(leaf_id) or catalog.is_appointment(root_id):
            continue
        roots.add(int(root_id))
    return roots


def _virtual_skip_row(leaf_id: int, next_at: int) -> Dict[str, Any]:
    """推理期虚拟上次开始：开始时刻为被跳过的猜点，用量与用时留空。"""
    return {
        "eventId": int(leaf_id),
        "startTime": int(next_at),
        "endTime": 0,
        "eventNumber": 0,
        _INFER_VIRTUAL_KEY: True,
    }


def is_infer_virtual_row(row: Dict[str, Any]) -> bool:
    """是否为推理期虚拟跳过行。"""
    return bool(row.get(_INFER_VIRTUAL_KEY))


def _roll_overdue_leaf_item(
    model: Dict[str, Any],
    ordered: List[Dict[str, Any]],
    catalog: EventCatalog,
    leaf_id: int,
    item: Dict[str, Any],
    now: int,
    pin_ids: Optional[List[int]] = None,
) -> Optional[Tuple[Dict[str, Any], List[Dict[str, Any]]]]:
    """
    原猜点超时满 2 小时后，把被跳过点当作虚拟上次开始，继续猜后面那一次。

    新点仍超时满 2 小时就再跳。给不出前进点则省略该叶。出口 lastStart 仍是真实上次开始。
    """
    real_last_start = int(item.get("lastStart") or 0)
    infer_ordered = list(ordered)
    skipped = int(item.get("nextAt") or 0)
    current = dict(item)
    for _ in range(_MAX_OVERDUE_ROLLS):
        phantom = _virtual_skip_row(leaf_id, skipped)
        infer_ordered = infer_ordered + [phantom]
        guessed = _predict_leaf_item(
            model, infer_ordered, catalog, leaf_id, phantom, pin_ids=pin_ids
        )
        if not guessed:
            return None
        new_next = int(guessed.get("nextAt") or 0)
        if new_next <= skipped:
            return None
        guessed["lastStart"] = real_last_start
        current = guessed
        if not _skip_overdue_next_at(new_next, now):
            return current, infer_ordered
        skipped = new_next
    return None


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
    原猜点超过 12 小时省略；满 2 小时且未超过 12 小时则改猜下一次。now 同时用于过期窗口与原因日界。
    非预约根下若有进行中用时，该根全部叶子跳过下次出口，含同根未在计时的叶子。
    """
    query_now = _infer_now(now)
    ordered = sort_mixed_oldest_first(rows_newest_first)
    pin_ids = pin_leaf_ids(catalog, ordered)
    in_progress_roots = _in_progress_root_ids(ordered, catalog)
    last_row_by_leaf: Dict[int, Dict[str, Any]] = {}
    for row in ordered:
        leaf_id = _leaf_key(_event_id(row))
        if leaf_id > 0:
            last_row_by_leaf[leaf_id] = row
    events: List[Dict[str, Any]] = []
    for leaf_id, last in last_row_by_leaf.items():
        root_id = catalog.root_id(leaf_id) or leaf_id
        is_appt = catalog.is_appointment(leaf_id) or catalog.is_appointment(root_id)
        # 进行中根先省略，不再走 12 小时闸或 2 小时改猜。
        if not is_appt and int(root_id) in in_progress_roots:
            continue
        item = _predict_leaf_item(model, ordered, catalog, leaf_id, last, pin_ids=pin_ids)
        if not item:
            continue
        reason_ordered = ordered
        orig_next = int(item.get("nextAt") or 0)
        # 12 小时省略看原猜点；超过则不改猜。预约不套过点闸。
        if not is_appt and _stale_overdue_next_at(orig_next, query_now):
            continue
        # 满 2 小时且未超过 12 小时：虚拟上次开始改猜后面那一次。
        if not is_appt and _skip_overdue_next_at(orig_next, query_now):
            rolled = _roll_overdue_leaf_item(
                model, ordered, catalog, leaf_id, item, query_now, pin_ids=pin_ids
            )
            if not rolled:
                continue
            item, reason_ordered = rolled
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

            attach_leaf_reason(
                out,
                model,
                reason_ordered,
                catalog,
                leaf_id,
                now=query_now,
                real_ordered=ordered,
            )
        except Exception as exc:
            logger.warning("叶子预测原因计算失败 leaf=%d err=%s", leaf_id, exc)
        events.append(out)
    events.sort(key=lambda x: int(x.get("nextAt") or 0))
    return events
