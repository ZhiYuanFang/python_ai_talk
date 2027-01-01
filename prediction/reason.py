"""
本来预计与综合因素的钟点原因

业务说明：
当前预计用该叶自身加影响名单的完整可见窗。
本来预计用同一套按叶头，推理时只留该叶自己的记录。
综合因素取当次综合特征里的其它可见记录，最多 3 条，可含上次开始之前的记录。
摘要按本来预计、综合因素、当前时刻与用量或用时来写。
不写中位间隔，也不写 nextAt 减 lastStart。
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


def _visible_hist(
    ordered: List[Dict[str, Any]],
    catalog: EventCatalog,
    leaf_id: int,
) -> List[Dict[str, Any]]:
    """该叶综合推理能看见的记录：自身加影响名单。"""
    return [
        row
        for row in ordered
        if catalog.event_visible_to_leaf(_event_id(row), leaf_id)
    ]


def _visible_tape_rows(
    ordered: List[Dict[str, Any]],
    catalog: EventCatalog,
    leaf_id: int,
) -> List[Dict[str, Any]]:
    tape = int(FEATURE_TAPE) if int(FEATURE_TAPE) > 0 else 32
    if tape <= 0:
        tape = 32
    return _visible_hist(ordered, catalog, leaf_id)[-tape:]


def _self_only_history(ordered: List[Dict[str, Any]], leaf_id: int) -> List[Dict[str, Any]]:
    """只留该叶自己的记录，供本来预计再推理。"""
    lid = int(leaf_id)
    return [row for row in ordered if _event_id(row) == lid]


def _row_key(row: Dict[str, Any]) -> Tuple[str, Any]:
    hid = _history_id(row)
    if hid > 0:
        return ("h", hid)
    return ("o", id(row))


def _other_visible_feature_rows(
    ordered: List[Dict[str, Any]],
    catalog: EventCatalog,
    leaf_id: int,
) -> List[Dict[str, Any]]:
    """
    当次综合特征里的其它可见记录。

    含可见 tape 中的其它事件，以及为该叶钉住的其它事件最近用量或用时来源。
    """
    lid = int(leaf_id)
    out: List[Dict[str, Any]] = []
    seen = set()

    def add(row: Dict[str, Any]) -> None:
        eid = _event_id(row)
        if eid == lid or not catalog.event_visible_to_leaf(eid, lid):
            return
        key = _row_key(row)
        if key in seen:
            return
        seen.add(key)
        out.append(row)

    for row in _visible_tape_rows(ordered, catalog, lid):
        add(row)
    last_amt: Dict[int, Dict[str, Any]] = {}
    last_dur: Dict[int, Dict[str, Any]] = {}
    for row in ordered:
        eid = _event_id(row)
        if not catalog.event_visible_to_leaf(eid, lid):
            continue
        if float(_event_number(row) or 0) > 0:
            last_amt[eid] = row
        if _duration_sec(row) > 0:
            last_dur[eid] = row
    for mapping in (last_amt, last_dur):
        for row in mapping.values():
            add(row)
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
        if _event_id(row) == int(leaf_id) and is_unix_seconds(_start_time(row))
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


def _leaf_summary(reason: Dict[str, Any]) -> str:
    baseline = reason.get("baseline") or {}
    conclusion = reason.get("conclusion") or {}
    base_at = int(baseline.get("nextAt") or 0)
    next_at = int(conclusion.get("nextAt") or 0)
    base_expect = _expect_phrase(baseline)
    now_expect = _expect_phrase(conclusion)
    influences = list(reason.get("influences") or [])
    if influences:
        names = []
        for inf in influences[:_TOP_N]:
            title = str(inf.get("title") or inf.get("eventId") or "记录")
            names.append(f"{_clock_phrase(int(inf.get('startAt') or 0))} {title}".strip())
        situation = "、".join(names)
        if base_at > 0:
            base_bits = [f"本来预计 {_clock_phrase(base_at)} 发生"]
            if base_expect:
                base_bits.append(base_expect)
        else:
            base_bits = ["本来预计暂无"]
        now_bits = [f"当前预计 {_clock_phrase(next_at)}"]
        if now_expect:
            now_bits.append(now_expect)
        return (
            f"{'，'.join(base_bits)}。综合因素 {situation}。"
            f"{'，'.join(now_bits)}。"
        )
    usual = reason.get("usual") or {}
    clocks = [_clock_phrase(int(ts)) for ts in list(usual.get("recentStarts") or []) if int(ts or 0) > 0]
    habit = f"近几次开始 {'、'.join(clocks)}" if clocks else "已有该事件记录"
    now_bits = [f"本次预计 {_clock_phrase(next_at)}"]
    if now_expect:
        now_bits.append(now_expect)
    if base_at > 0:
        return f"本来预计 {_clock_phrase(base_at)}。{habit}。{'，'.join(now_bits)}。"
    return f"{habit}。{'，'.join(now_bits)}。"


def _eta_summary(reason: Dict[str, Any]) -> str:
    usual = reason.get("usual") or {}
    conclusion = reason.get("conclusion") or {}
    dur = int(usual.get("durationSec") or 0)
    usual_text = f"已观察用时约 {_fmt_sec(dur)}" if dur > 0 else "已观察用时样本不足"
    end_at = int(conclusion.get("expectEndAt") or 0)
    clock = _fmt_clock(end_at)
    expect_dur = int(conclusion.get("expectDurationSec") or 0)
    concl_bits: List[str] = []
    if clock:
        concl_bits.append(f"本次预计 {clock} 结束")
    if expect_dur > 0:
        concl_bits.append(f"用时约 {_fmt_sec(expect_dur)}")
    influences = list(reason.get("influences") or [])
    inf_bits: List[str] = []
    for inf in influences[:_TOP_N]:
        title = str(inf.get("title") or inf.get("eventId") or "记录")
        clock_inf = _fmt_clock(int(inf.get("startAt") or 0))
        delta = int(inf.get("expectEndAtDeltaSec") or 0)
        if inf.get("droppedPoint"):
            inf_bits.append(f"抽掉 {title} {clock_inf} 后本次结束点消失".strip())
        else:
            sign = "+" if delta > 0 else ""
            inf_bits.append(f"抽掉 {title} {clock_inf} 后结束时刻变化 {sign}{delta} 秒".strip())
    inf_text = "；".join(inf_bits) if inf_bits else "近窗抽掉后变化不明显"
    concl_text = "，".join(concl_bits) if concl_bits else "本次已给出预计结束"
    return f"{usual_text}。影响：{inf_text}。{concl_text}。"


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
) -> Dict[str, Any]:
    """完整窗得到当前预计后，用只留该叶自身记录的同一套头给出本来预计。"""
    pin_ids = pin_leaf_ids(catalog, ordered)
    full_next = int(item.get("nextAt") or 0)
    last = _last_row_for_leaf(ordered, leaf_id)
    factor_rows = _other_visible_feature_rows(ordered, catalog, leaf_id)
    baseline_item: Dict[str, Any] = {"nextAt": 0}
    if last is not None:
        if not factor_rows:
            # 当次综合特征没有其它可见事件时，本来预计等于当前预计。
            baseline_item = dict(item)
        else:
            self_hist = _self_only_history(ordered, leaf_id)
            guessed = _predict_leaf_item(
                model, self_hist, catalog, leaf_id, last, pin_ids=pin_ids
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
        "usual": _usual_block(model, ordered, catalog, leaf_id),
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
) -> None:
    if int(item.get("nextAt") or 0) <= 0:
        return
    item["reason"] = build_leaf_reason(item, model, ordered, catalog, leaf_id)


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
