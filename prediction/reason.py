"""
本来预计与今日综合因素的钟点原因

业务说明：
当前预计用该叶自身加影响名单的完整可见窗；过点满 2 小时改猜后，原因跟改猜后的推理窗。
本来预计用同一套按叶头，保留该叶自身记录与今日之前的关联其它事件。
综合因素只取今日关联其它记录，最多 3 条，可含该叶上次开始之前的今日记录。
摘要写成给用户看的白话：本来预计、合成一句的综合因素、当前预计，并说明早晚或多或少。
不写中位间隔，也不写抽掉一条后的秒差。
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from prediction.catalog import EventCatalog
from prediction.samples import (
    _event_id,
    _event_number,
    _history_id,
    _start_time,
    sort_mixed_oldest_first,
)
from prediction.settings import FEATURE_TAPE
from prediction.time_units import is_duration_seconds, is_unix_seconds
from prediction.trainer import (
    _duration_sec,
    _predict_leaf_item,
    _shanghai_day_start,
    is_infer_virtual_row,
    pin_leaf_ids,
    predict_leaf_duration,
)

logger = logging.getLogger(__name__)

_SHANGHAI = timezone(timedelta(hours=8))
_TOP_N = 3


def _tape_rows(ordered: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    tape = int(FEATURE_TAPE) if int(FEATURE_TAPE) > 0 else 32
    if tape <= 0:
        tape = 32
    return list(ordered[-tape:])


def _infer_now(now: Optional[int] = None) -> int:
    """推理当下；未传入合法 unix 秒时用上海当前时刻。"""
    if now is not None and is_unix_seconds(int(now)):
        return int(now)
    return int(datetime.now(tz=_SHANGHAI).timestamp())


def _habit_history(
    ordered: List[Dict[str, Any]],
    catalog: EventCatalog,
    leaf_id: int,
    today_start: int,
) -> List[Dict[str, Any]]:
    """
    本来预计习惯窗：该叶自己的全部记录，加上今日之前的关联其它事件。

    今日关联其它事件不进入习惯窗，留给综合因素。
    """
    lid = int(leaf_id)
    out: List[Dict[str, Any]] = []
    for row in ordered:
        eid = _event_id(row)
        if eid == lid:
            out.append(row)
            continue
        if not catalog.event_visible_to_leaf(eid, lid):
            continue
        start = _start_time(row)
        if is_unix_seconds(start) and int(start) < int(today_start):
            out.append(row)
    return out


def _today_related_other_rows(
    ordered: List[Dict[str, Any]],
    catalog: EventCatalog,
    leaf_id: int,
    today_start: int,
) -> List[Dict[str, Any]]:
    """今日关联其它记录：影响名单内、开始时刻落在今日，含该叶上次开始之前的今日记录。"""
    lid = int(leaf_id)
    out: List[Dict[str, Any]] = []
    for row in ordered:
        eid = _event_id(row)
        if eid == lid or not catalog.event_visible_to_leaf(eid, lid):
            continue
        start = _start_time(row)
        if is_unix_seconds(start) and int(start) >= int(today_start):
            out.append(row)
    return out


def _drop_row(ordered: List[Dict[str, Any]], dropped: Dict[str, Any]) -> List[Dict[str, Any]]:
    """从完整推理窗去掉这一条，剩余窗再重算特征。"""
    return [row for row in ordered if row is not dropped]


def _last_row_for_leaf(ordered: List[Dict[str, Any]], leaf_id: int) -> Optional[Dict[str, Any]]:
    last = None
    for row in ordered:
        if _event_id(row) == int(leaf_id):
            last = row
    return last


def _fmt_sec(sec: int) -> str:
    n = abs(int(sec or 0))
    if n <= 0:
        return "0 分钟"
    hours, rem = divmod(n, 3600)
    minutes = rem // 60
    if hours > 0 and minutes > 0:
        return f"{hours} 小时 {minutes} 分钟"
    if hours > 0:
        return f"{hours} 小时"
    if minutes > 0:
        return f"{minutes} 分钟"
    return f"{n} 秒"


def _fmt_clock(ts: int) -> str:
    if not is_unix_seconds(ts):
        return ""
    return datetime.fromtimestamp(int(ts), tz=_SHANGHAI).strftime("%m-%d %H:%M")


def _observed_median_duration(ordered: List[Dict[str, Any]], leaf_id: int) -> int:
    vals = [
        _duration_sec(row)
        for row in ordered
        if _event_id(row) == int(leaf_id) and _duration_sec(row) > 0
    ]
    if not vals:
        return 0
    sec = int(round(float(np.median(np.array(vals, dtype=float)))))
    return sec if is_duration_seconds(sec) else 0


def _observed_median_amount(ordered: List[Dict[str, Any]], leaf_id: int) -> int:
    vals = [
        float(_event_number(row))
        for row in ordered
        if _event_id(row) == int(leaf_id) and _event_number(row) > 0
    ]
    if not vals:
        return 0
    amt = int(round(float(np.median(np.array(vals, dtype=float)))))
    return amt if amt > 0 else 0


def _recent_starts(ordered: List[Dict[str, Any]], leaf_id: int, limit: int = 3) -> List[int]:
    starts = [
        _start_time(row)
        for row in ordered
        if _event_id(row) == int(leaf_id)
        and is_unix_seconds(_start_time(row))
        and not is_infer_virtual_row(row)
    ]
    return starts[-limit:]


def _usual_block(
    model: Dict[str, Any],
    ordered: List[Dict[str, Any]],
    catalog: EventCatalog,
    leaf_id: int,
) -> Dict[str, Any]:
    usual: Dict[str, Any] = {"recentStarts": _recent_starts(ordered, leaf_id)}
    etype = catalog.event_type(leaf_id)
    if etype == "time" or (etype != "number" and etype != "one"):
        dur = _observed_median_duration(ordered, leaf_id)
        if dur > 0:
            usual["durationSec"] = dur
    if etype != "time" and etype != "one":
        amt = _observed_median_amount(ordered, leaf_id)
        if amt > 0:
            usual["amount"] = amt
            unit = str((model.get("units") or {}).get(str(leaf_id)) or catalog.unit(leaf_id) or "").strip()
            if unit:
                usual["unit"] = unit
    return usual


def _influence_identity(row: Dict[str, Any], catalog: EventCatalog) -> Dict[str, Any]:
    eid = _event_id(row)
    item: Dict[str, Any] = {
        "eventId": eid,
        "startAt": _start_time(row),
    }
    hid = _history_id(row)
    if hid > 0:
        item["historyId"] = str(hid)
    title = catalog.title(eid)
    if title:
        item["title"] = title
    return item


def _expect_delta(full: Dict[str, Any], loo: Optional[Dict[str, Any]]) -> Tuple[int, int]:
    full_kind = str(full.get("expectKind") or "").strip()
    if full_kind == "duration":
        base = int(full.get("expectDurationSec") or 0)
        other = int((loo or {}).get("expectDurationSec") or 0) if loo else 0
        return other - base, 0
    if full_kind == "amount":
        base = int(round(float(full.get("expectAmount") or 0)))
        other = int(round(float((loo or {}).get("expectAmount") or 0))) if loo else 0
        return 0, other - base
    return 0, 0


def _rank_leaf_influences(cands: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    def key(item: Dict[str, Any]) -> Tuple[int, int]:
        next_delta = abs(int(item.get("nextAtDeltaSec") or 0))
        expect_delta = abs(int(item.get("expectDurationDeltaSec") or 0)) + abs(
            int(item.get("expectAmountDelta") or 0)
        )
        return (next_delta, expect_delta)

    ranked = sorted(cands, key=key, reverse=True)
    return ranked[:_TOP_N]


def _rank_eta_influences(cands: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    def key(item: Dict[str, Any]) -> int:
        return abs(int(item.get("expectEndAtDeltaSec") or 0)) or abs(
            int(item.get("expectDurationDeltaSec") or 0)
        )

    ranked = sorted(cands, key=key, reverse=True)
    return ranked[:_TOP_N]


def _expect_phrase(block: Dict[str, Any]) -> str:
    kind = str(block.get("expectKind") or "").strip()
    if kind == "duration":
        dur = int(block.get("expectDurationSec") or 0)
        if dur > 0:
            return f"用时约 {_fmt_sec(dur)}"
    if kind == "amount":
        amt = int(block.get("expectAmount") or 0)
        if amt > 0:
            unit = str(block.get("expectUnit") or "").strip()
            return f"用量约 {amt}{unit}"
    return ""


def _clock_phrase(ts: int) -> str:
    clock = _fmt_clock(ts)
    return clock or "未知时刻"


def _factor_situation(influences: List[Dict[str, Any]]) -> str:
    """把最多 3 条因素合成一句，每条仍带钟点与事件名。"""
    names = []
    for inf in list(influences or [])[:_TOP_N]:
        title = str(inf.get("title") or inf.get("eventId") or "记录")
        names.append(f"{_clock_phrase(int(inf.get('startAt') or 0))} {title}".strip())
    return "、".join(names)


def _expect_change_dir(baseline: Dict[str, Any], conclusion: Dict[str, Any]) -> int:
    """当前用量或用时相对本来预计：多了为 1，少了为 -1，没变为 0。"""
    base_kind = str(baseline.get("expectKind") or "").strip()
    now_kind = str(conclusion.get("expectKind") or "").strip()
    if base_kind == "amount" or now_kind == "amount":
        base_amt = int(round(float(baseline.get("expectAmount") or 0)))
        now_amt = int(round(float(conclusion.get("expectAmount") or 0)))
        if base_amt > 0 and now_amt > 0:
            if now_amt > base_amt:
                return 1
            if now_amt < base_amt:
                return -1
    if base_kind == "duration" or now_kind == "duration":
        base_dur = int(baseline.get("expectDurationSec") or 0)
        now_dur = int(conclusion.get("expectDurationSec") or 0)
        if base_dur > 0 and now_dur > 0:
            if now_dur > base_dur:
                return 1
            if now_dur < base_dur:
                return -1
    return 0


def _leaf_adjust_phrase(baseline: Dict[str, Any], conclusion: Dict[str, Any]) -> str:
    """按本来预计与当前预计说明往后、往前，或多了、少了。不报秒差。"""
    base_at = int(baseline.get("nextAt") or 0)
    next_at = int(conclusion.get("nextAt") or 0)
    clock = _clock_phrase(next_at)
    now_expect = _expect_phrase(conclusion)
    expect_tail = f"，{now_expect}" if now_expect else ""
    expect_dir = _expect_change_dir(baseline, conclusion)
    more_less = ""
    if expect_dir > 0:
        more_less = "，比本来预计多了"
    elif expect_dir < 0:
        more_less = "，比本来预计少了"
    if base_at > 0 and next_at > base_at:
        return f"往后调到 {clock}{expect_tail}{more_less}"
    if base_at > 0 and next_at > 0 and next_at < base_at:
        return f"往前调到 {clock}{expect_tail}{more_less}"
    if expect_dir != 0:
        return f"时刻仍是 {clock}{expect_tail}{more_less}"
    if next_at > 0:
        return f"当前仍按 {clock} 预计{expect_tail}"
    return f"当前预计已给出{expect_tail}"


def _leaf_summary(reason: Dict[str, Any]) -> str:
    baseline = reason.get("baseline") or {}
    conclusion = reason.get("conclusion") or {}
    base_at = int(baseline.get("nextAt") or 0)
    base_expect = _expect_phrase(baseline)
    influences = list(reason.get("influences") or [])
    if base_at > 0:
        base_bits = [f"本来预计 {_clock_phrase(base_at)}"]
        if base_expect:
            base_bits.append(base_expect)
        base_text = "，".join(base_bits)
    else:
        base_text = "本来预计暂无"
    adjust = _leaf_adjust_phrase(baseline, conclusion)
    situation = _factor_situation(influences)
    # 有综合因素时合成一句，并保留各条钟点；没有因素时不编造「因为」。
    if situation:
        return f"{base_text}。因为 {situation}，所以{adjust}。"
    return f"{base_text}。{adjust}。"


def _eta_summary(reason: Dict[str, Any]) -> str:
    usual = reason.get("usual") or {}
    conclusion = reason.get("conclusion") or {}
    dur = int(usual.get("durationSec") or 0)
    usual_text = f"已观察用时约 {_fmt_sec(dur)}" if dur > 0 else ""
    end_at = int(conclusion.get("expectEndAt") or 0)
    clock = _fmt_clock(end_at)
    expect_dur = int(conclusion.get("expectDurationSec") or 0)
    end_text = f"这次预计 {clock} 结束" if clock else "这次已给出预计结束"
    if expect_dur > 0:
        end_text = f"{end_text}，用时约 {_fmt_sec(expect_dur)}"
    situation = _factor_situation(list(reason.get("influences") or []))
    # 进行中原因改成白话，不写抽掉或秒差。
    if situation:
        body = f"结合 {situation}，{end_text}"
    else:
        body = end_text
    if usual_text:
        return f"{usual_text}。{body}。"
    return f"{body}。"


def _copy_expect(src: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {"nextAt": int(src.get("nextAt") or 0)}
    kind = str(src.get("expectKind") or "").strip()
    if kind == "duration":
        out["expectKind"] = "duration"
        out["expectDurationSec"] = int(src.get("expectDurationSec") or 0)
    elif kind == "amount":
        out["expectKind"] = "amount"
        out["expectAmount"] = int(round(float(src.get("expectAmount") or 0)))
        unit = str(src.get("expectUnit") or "").strip()
        if unit:
            out["expectUnit"] = unit
    return out


def build_leaf_reason(
    item: Dict[str, Any],
    model: Dict[str, Any],
    ordered: List[Dict[str, Any]],
    catalog: EventCatalog,
    leaf_id: int,
    now: Optional[int] = None,
    real_ordered: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """完整窗得到当前预计后，用习惯窗同一套头给出本来预计。改猜后 ordered 为推理窗。"""
    pin_src = real_ordered if real_ordered is not None else ordered
    pin_ids = pin_leaf_ids(catalog, pin_src)
    full_next = int(item.get("nextAt") or 0)
    last = _last_row_for_leaf(ordered, leaf_id)
    today_start = _shanghai_day_start(_infer_now(now))
    factor_rows = _today_related_other_rows(ordered, catalog, leaf_id, today_start)
    baseline_item: Dict[str, Any] = {"nextAt": 0}
    if last is not None:
        if not factor_rows:
            # 今日没有关联其它事件时，习惯窗与综合窗一致，本来预计等于当前预计。
            baseline_item = dict(item)
        else:
            habit_hist = _habit_history(ordered, catalog, leaf_id, today_start)
            guessed = _predict_leaf_item(
                model, habit_hist, catalog, leaf_id, last, pin_ids=pin_ids
            )
            if guessed:
                baseline_item = guessed
    cands: List[Dict[str, Any]] = []
    if last is not None:
        for row in factor_rows:
            remaining = _drop_row(ordered, row)
            loo = _predict_leaf_item(
                model, remaining, catalog, leaf_id, last, pin_ids=pin_ids
            )
            inf = _influence_identity(row, catalog)
            if not loo:
                inf["nextAt"] = 0
                inf["droppedPoint"] = True
                inf["nextAtDeltaSec"] = -full_next
            else:
                loo_next = int(loo.get("nextAt") or 0)
                inf["nextAt"] = loo_next
                inf["droppedPoint"] = False
                inf["nextAtDeltaSec"] = loo_next - full_next
            dur_delta, amt_delta = _expect_delta(item, loo)
            inf["expectDurationDeltaSec"] = dur_delta
            inf["expectAmountDelta"] = amt_delta
            cands.append(inf)
    conclusion = _copy_expect(item)
    conclusion["nextAt"] = full_next
    kind = str(item.get("expectKind") or "").strip()
    if kind == "duration":
        conclusion["expectKind"] = "duration"
        conclusion["expectDurationSec"] = int(item.get("expectDurationSec") or 0)
    elif kind == "amount":
        conclusion["expectKind"] = "amount"
        conclusion["expectAmount"] = int(round(float(item.get("expectAmount") or 0)))
        unit = str(item.get("expectUnit") or "").strip()
        if unit:
            conclusion["expectUnit"] = unit
    reason = {
        "usual": _usual_block(model, pin_src, catalog, leaf_id),
        "baseline": _copy_expect(baseline_item),
        "influences": _rank_leaf_influences(cands),
        "conclusion": conclusion,
    }
    reason["summary"] = _leaf_summary(reason)
    return reason


def attach_leaf_reason(
    item: Dict[str, Any],
    model: Dict[str, Any],
    ordered: List[Dict[str, Any]],
    catalog: EventCatalog,
    leaf_id: int,
    now: Optional[int] = None,
    real_ordered: Optional[List[Dict[str, Any]]] = None,
) -> None:
    if int(item.get("nextAt") or 0) <= 0:
        return
    item["reason"] = build_leaf_reason(
        item, model, ordered, catalog, leaf_id, now=now, real_ordered=real_ordered
    )


def build_eta_reason(
    *,
    model: Dict[str, Any],
    rows_newest_first: List[Dict[str, Any]],
    catalog: EventCatalog,
    leaf_id: int,
    start_at: int,
    expect_end_at: int,
    query_at: int,
) -> Dict[str, Any]:
    """进行中 ETA 在当前墙钟估时后，按抽掉一条再推理汇总结束原因。"""
    ordered = sort_mixed_oldest_first(rows_newest_first)
    pin_ids = pin_leaf_ids(catalog, ordered)
    full_dur = int(expect_end_at - start_at) if expect_end_at > start_at else 0
    cands: List[Dict[str, Any]] = []
    for row in _tape_rows(ordered):
        if not catalog.event_visible_to_leaf(_event_id(row), leaf_id):
            continue
        remaining = _drop_row(ordered, row)
        loo_dur = predict_leaf_duration(
            model,
            remaining,
            catalog,
            leaf_id,
            query_at,
            pin_ids=pin_ids,
        )
        inf = _influence_identity(row, catalog)
        if loo_dur <= 0:
            inf["expectDurationDeltaSec"] = -int(full_dur or 0)
            inf["expectEndAtDeltaSec"] = -int(full_dur or 0)
            inf["droppedPoint"] = True
        else:
            loo_end = start_at + loo_dur
            inf["expectDurationDeltaSec"] = int(loo_dur) - int(full_dur)
            inf["expectEndAtDeltaSec"] = int(loo_end) - int(expect_end_at)
            inf["droppedPoint"] = False
        cands.append(inf)
    usual = _usual_block(model, ordered, catalog, leaf_id)
    reason = {
        "usual": usual,
        "influences": _rank_eta_influences(cands),
        "conclusion": {
            "expectEndAt": int(expect_end_at),
            "expectDurationSec": int(full_dur),
            "queryAt": int(query_at),
        },
    }
    reason["summary"] = _eta_summary(reason)
    return reason


def attach_eta_reason(
    item: Dict[str, Any],
    *,
    model: Dict[str, Any],
    rows_newest_first: List[Dict[str, Any]],
    catalog: EventCatalog,
    query_at: int,
) -> None:
    end_at = int(item.get("expectEndAt") or 0)
    start_at = int(item.get("startAt") or 0)
    leaf_id = int(item.get("leafEventId") or 0)
    if end_at <= 0 or start_at <= 0 or leaf_id <= 0:
        return
    item["reason"] = build_eta_reason(
        model=model,
        rows_newest_first=rows_newest_first,
        catalog=catalog,
        leaf_id=leaf_id,
        start_at=start_at,
        expect_end_at=end_at,
        query_at=query_at,
    )
