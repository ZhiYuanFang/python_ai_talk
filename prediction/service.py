"""
按宝宝在线学习 / 推理编排

业务说明：
首训须宝宝非预约合计不少于 30 条，样本为 ML 窗内最近最多 1000 条混合非预约。
新增用通知载荷逐条 partial_fit；改删与补记按窗内近 1000 条重建。
推理出口仍按今日桶。infer 与 deliver 都只返回 JSON，不写 Pro 键。不走亲和回落。
只读 status 返回当下门槛进度、学习健康与运维中文说明。
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

import joblib

from prediction.alerts import build_alerts
from prediction.catalog import EventCatalog
from prediction.model_store import (
    device_lock,
    has_published_model,
    load_meta,
    load_meta_readonly,
    load_published_model,
    published_model_path_readonly,
    publish_model,
    save_meta,
)
from prediction.ml_window import MlWindowError
from prediction.samples import (
    _end_time,
    _event_id,
    _event_number,
    _history_id,
    _start_time,
    count_non_appointment_gate,
    fetch_train_window,
    is_non_appointment_row,
    sample_digest,
    sort_mixed_oldest_first,
)
from prediction.settings import MIN_NON_APPT
from prediction.time_units import is_duration_seconds, is_unix_seconds
from prediction.trainer import (
    fit_online_model,
    infer_online,
    is_online_model,
    learn_record,
    model_feature_dim_matches,
    model_times_are_seconds,
)

logger = logging.getLogger(__name__)


def _not_ready(reason: str, sample_count: int, samples: list | None = None) -> Dict[str, Any]:
    return {
        "ready": False,
        "reason": reason,
        "sampleCount": sample_count,
        "events": [],
        "alerts": [],
        "activeEtas": [],
        "samples": samples or [],
        "retrainStarted": False,
        "learned": False,
        "mutation": "",
    }


def resolve_mutation(mutation: Optional[str], created_non_appointment: bool) -> str:
    raw = str(mutation or "").strip().lower()
    if raw in ("create", "rebuild", "none"):
        return raw
    if created_non_appointment:
        return "create"
    return "none"


def _stored_feature_dim(model: Any) -> int:
    """读取模型保存的特征长度；缺项或非法视为 0。"""
    if not isinstance(model, dict):
        return 0
    try:
        return max(0, int(model.get("featureDim") or 0))
    except (TypeError, ValueError):
        return 0


def _load_online(device_no: str) -> Optional[Dict[str, Any]]:
    if not has_published_model(device_no):
        return None
    model = load_published_model(device_no)
    if not is_online_model(model):
        logger.info("旧版模型作废，待首训 deviceNoLen=%d", len(device_no))
        return None
    if not model_times_are_seconds(model):
        logger.info("模型时刻或间隔不是秒级量级，待重建 deviceNoLen=%d", len(device_no))
        return None
    if _stored_feature_dim(model) <= 0:
        logger.info("模型缺少特征长度，待重建 deviceNoLen=%d", len(device_no))
        return None
    return model


def _reject_if_dim_mismatch(
    model: Optional[Dict[str, Any]],
    catalog: EventCatalog,
    window: List[Dict[str, Any]],
    device_no: str,
) -> Optional[Dict[str, Any]]:
    """特征长度与当前目录/窗口不符时当作不可推理。"""
    if model is None:
        return None
    if model_feature_dim_matches(model, catalog, sort_mixed_oldest_first(window)):
        return model
    logger.info("特征长度不符，待重建 deviceNoLen=%d", len(device_no))
    return None


def _persist(device_no: str, model: Dict[str, Any]) -> None:
    publish_model(device_no, model)
    save_meta(
        device_no,
        {
            "lastLearnedHistoryId": int(model.get("lastHistoryId") or 0),
            "lastLearnedStartTime": int(model.get("lastStartTime") or 0),
            "trainedAt": int(time.time()),
            "version": int(model.get("version") or 0),
        },
    )


def _rebuild(device_no: str, catalog: EventCatalog) -> tuple[Optional[Dict[str, Any]], List[Dict[str, Any]], int]:
    window, count, pages = fetch_train_window(device_no, catalog)
    if len(window) < MIN_NON_APPT:
        return None, window, count
    model = fit_online_model(window, catalog)
    _persist(device_no, model)
    logger.info(
        "重建在线模型 deviceNoLen=%d n=%d pages=%d",
        len(device_no),
        len(window),
        pages,
    )
    return model, window, count


def _head_updates(model: Dict[str, Any], key: str) -> int:
    """读取在线模型某一头的更新次数。"""
    head = model.get(key)
    if not isinstance(head, dict):
        return 0
    try:
        return max(0, int(head.get("n") or 0))
    except (TypeError, ValueError):
        return 0


def _empty_health() -> Dict[str, int]:
    return {
        "intervalUpdates": 0,
        "durationUpdates": 0,
        "amountUpdates": 0,
        "lastLearnedHistoryId": 0,
        "lastLearnedStartTime": 0,
    }


def _inspect_disk(device_no: str) -> Dict[str, Any]:
    """只读判定盘上模型，不创建目录。"""
    path = published_model_path_readonly(device_no)
    meta = load_meta_readonly(device_no)
    trained_at = int(meta.get("trainedAt") or 0)
    version = int(meta.get("version") or 0)
    health = _empty_health()
    if not path.is_file():
        return {
            "trained": False,
            "diskReason": "no_model",
            "trainedAt": trained_at,
            "version": version,
            "health": health,
        }
    try:
        model = joblib.load(path)
    except Exception as exc:
        logger.warning("只读加载模型失败 deviceNoLen=%d err=%s", len(device_no), exc)
        return {
            "trained": False,
            "diskReason": "unreadable_model",
            "trainedAt": trained_at,
            "version": version,
            "health": health,
        }
    if isinstance(model, dict):
        version = int(model.get("version") or version or 0)
    if not is_online_model(model):
        return {
            "trained": False,
            "diskReason": "legacy_model",
            "trainedAt": trained_at,
            "version": version,
            "health": health,
        }
    if not model_times_are_seconds(model):
        return {
            "trained": False,
            "diskReason": "unscaled_model",
            "trainedAt": trained_at,
            "version": version,
            "health": health,
        }
    if _stored_feature_dim(model) <= 0:
        return {
            "trained": False,
            "diskReason": "feature_dim_mismatch",
            "trainedAt": trained_at,
            "version": version,
            "health": health,
        }
    try:
        catalog = EventCatalog.load()
        window, _count, _pages = fetch_train_window(device_no, catalog)
        if not model_feature_dim_matches(model, catalog, sort_mixed_oldest_first(window)):
            return {
                "trained": False,
                "diskReason": "feature_dim_mismatch",
                "trainedAt": trained_at,
                "version": version,
                "health": health,
            }
    except Exception as exc:
        # 只读查询拉窗失败时，仍按盘上版本与已存长度给出当下态。
        logger.warning("只读核对特征长度失败 deviceNoLen=%d err=%s", len(device_no), exc)
    last_id = int(model.get("lastHistoryId") or meta.get("lastLearnedHistoryId") or 0)
    last_start = int(model.get("lastStartTime") or meta.get("lastLearnedStartTime") or 0)
    health = {
        "intervalUpdates": _head_updates(model, "nextAt"),
        "durationUpdates": _head_updates(model, "duration"),
        "amountUpdates": _head_updates(model, "amount"),
        "lastLearnedHistoryId": last_id,
        "lastLearnedStartTime": last_start,
    }
    return {
        "trained": True,
        "diskReason": "",
        "trainedAt": trained_at,
        "version": version,
        "health": health,
    }


def _count_gate_readonly(device_no: str) -> tuple[bool, int]:
    """
    只读计当前非预约条数，满门槛即停。

    拉史或目录失败时返回未知，不编造条数。
    """
    try:
        catalog = EventCatalog.load()
        count, _pages = count_non_appointment_gate(device_no, catalog)
        return True, int(count)
    except Exception as exc:
        logger.warning("只读门槛计数失败 deviceNoLen=%d err=%s", len(device_no), exc)
        return False, 0


def _ops_reason_message(
    *,
    trained: bool,
    disk_reason: str,
    sample_known: bool,
    sample_count: int,
    sample_gate: int,
) -> tuple[str, str]:
    """按当下盘态与门槛生成机器码和运维中文说明。"""
    unknown_tail = "门槛进度暂时查不到"
    if disk_reason == "unreadable_model":
        msg = "模型文件无法读取"
        if not sample_known:
            msg = f"{msg}。{unknown_tail}"
        return "unreadable_model", msg
    if disk_reason == "legacy_model":
        msg = "盘上仍是旧版模型，尚未换成当前在线模型"
        if not sample_known:
            msg = f"{msg}。{unknown_tail}"
        return "legacy_model", msg
    if disk_reason == "unscaled_model":
        msg = "盘上模型时刻或间隔不是 unix 秒量级，待按当前历史重建"
        if not sample_known:
            msg = f"{msg}。{unknown_tail}"
        return "unscaled_model", msg
    if disk_reason == "feature_dim_mismatch":
        msg = "盘上模型特征长度与当前目录不符，待按当前历史重建"
        if not sample_known:
            msg = f"{msg}。{unknown_tail}"
        return "feature_dim_mismatch", msg
    if not trained:
        if not sample_known:
            return disk_reason or "no_model", unknown_tail
        if sample_count < sample_gate:
            remain = sample_gate - sample_count
            return (
                "insufficient_samples",
                f"非预约历史不足 {sample_gate} 条，当前 {sample_count} 条，还差 {remain} 条",
            )
        return "no_model", "样本已满门槛，但还没有可用在线模型"
    if sample_known and sample_count < sample_gate:
        return "", f"模型已完成，但门槛已回落，当前非预约 {sample_count} 条，低于 {sample_gate} 条"
    if not sample_known:
        return "", f"已有可用在线模型，但{unknown_tail}"
    return "", "当前无失败"


def model_status(device_no: str) -> Dict[str, Any]:
    """
    只读查询宝宝模型运维状态。

    不训练、不推理、不写盘、不创建模型目录。
    失败原因只看本次查询当下，不回放上次 train/infer 异常。
    """
    dn = str(device_no or "").strip()
    if not dn:
        raise ValueError("deviceNo 不能为空")
    disk = _inspect_disk(dn)
    sample_known, sample_count = _count_gate_readonly(dn)
    sample_gate = int(MIN_NON_APPT)
    sample_ready = bool(sample_known and sample_count >= sample_gate)
    reason, message = _ops_reason_message(
        trained=bool(disk["trained"]),
        disk_reason=str(disk.get("diskReason") or ""),
        sample_known=sample_known,
        sample_count=sample_count,
        sample_gate=sample_gate,
    )
    health = disk.get("health") or _empty_health()
    return {
        "trained": bool(disk["trained"]),
        "reason": reason,
        "message": message,
        "trainedAt": int(disk.get("trainedAt") or 0),
        "version": int(disk.get("version") or 0),
        "sampleCount": int(sample_count if sample_known else 0),
        "sampleGate": sample_gate,
        "sampleKnown": bool(sample_known),
        "sampleReady": sample_ready,
        "intervalUpdates": int(health.get("intervalUpdates") or 0),
        "durationUpdates": int(health.get("durationUpdates") or 0),
        "amountUpdates": int(health.get("amountUpdates") or 0),
        "lastLearnedHistoryId": int(health.get("lastLearnedHistoryId") or 0),
        "lastLearnedStartTime": int(health.get("lastLearnedStartTime") or 0),
    }


def train_device(device_no: str) -> Dict[str, Any]:
    """显式首训或重建：不足 30 条拒绝；成功后发布当前版本在线模型。"""
    dn = str(device_no or "").strip()
    if not dn:
        raise ValueError("deviceNo 不能为空")
    catalog = EventCatalog.load()
    try:
        gate, _pages = count_non_appointment_gate(dn, catalog)
    except MlWindowError:
        return {
            "ready": False,
            "trained": False,
            "reason": "ml_window_missing",
            "sampleCount": 0,
            "samples": [],
        }
    if gate < MIN_NON_APPT:
        return {
            "ready": False,
            "trained": False,
            "reason": "insufficient_samples",
            "sampleCount": gate,
            "samples": [],
        }
    try:
        with device_lock(dn):
            model, window, count = _rebuild(dn, catalog)
    except MlWindowError:
        return {
            "ready": False,
            "trained": False,
            "reason": "ml_window_missing",
            "sampleCount": 0,
            "samples": [],
        }
    if model is None:
        return {
            "ready": False,
            "trained": False,
            "reason": "insufficient_samples",
            "sampleCount": count,
            "samples": sample_digest(window),
        }
    return {
        "ready": True,
        "trained": True,
        "reason": "",
        "sampleCount": count,
        "samples": sample_digest(window),
    }


def _decorate_item(
    item: Dict[str, Any],
    catalog: EventCatalog,
    bucket_id: int,
) -> Optional[Dict[str, Any]]:
    eid = int(item.get("eventId") or 0)
    next_at = int(item.get("nextAt") or 0)
    if eid <= 0 or not is_unix_seconds(next_at):
        return None
    out: Dict[str, Any] = {"eventId": eid, "nextAt": next_at}
    last_start = int(item.get("lastStart") or 0)
    if is_unix_seconds(last_start):
        out["lastStart"] = last_start
    median = int(item.get("medianSec") or 0)
    if is_duration_seconds(median):
        out["medianSec"] = median
    title = str(item.get("title") or catalog.title(bucket_id) or "").strip()
    if title:
        out["title"] = title
    parent = catalog.parent_event_name(bucket_id)
    if parent:
        out["parentEventName"] = parent
    if not catalog.is_merge_root(bucket_id):
        kind = str(item.get("expectKind") or "").strip()
        dur = int(item.get("expectDurationSec") or 0)
        if kind == "duration" and is_duration_seconds(dur):
            out["expectKind"] = "duration"
            out["expectDurationSec"] = dur
        elif kind == "amount" and float(item.get("expectAmount") or 0) > 0:
            out["expectKind"] = "amount"
            out["expectAmount"] = float(item["expectAmount"])
            unit = str(item.get("expectUnit") or "").strip()
            if unit:
                out["expectUnit"] = unit
    return out


def _build_active_etas(
    *,
    non_appt: List[Dict[str, Any]],
    events: List[Dict[str, Any]],
    catalog: EventCatalog,
) -> List[Dict[str, Any]]:
    by_event = {int(it.get("eventId") or 0): it for it in events}
    out: List[Dict[str, Any]] = []
    for row in non_appt:
        if _event_number(row) != 0:
            continue
        if _end_time(row) > 0:
            continue
        start = _start_time(row)
        if not is_unix_seconds(start):
            continue
        leaf = _event_id(row)
        root = catalog.root_id(leaf)
        bucket_id = catalog.bucket_key(leaf)
        merge = catalog.is_merge_root(bucket_id)
        item: Dict[str, Any] = {
            "rootEventId": root if root > 0 else leaf,
            "leafEventId": leaf,
            "startAt": start,
            "expectEndAt": 0,
        }
        hid = _history_id(row)
        if hid > 0:
            item["historyId"] = str(hid)
        title = catalog.title(leaf) or str(row.get("eventName") or "").strip()
        if title:
            item["title"] = title
        if not merge:
            pred = by_event.get(bucket_id) or {}
            dur = int(pred.get("expectDurationSec") or 0)
            end_at = start + dur
            if is_duration_seconds(dur) and is_unix_seconds(end_at):
                item["expectEndAt"] = end_at
        out.append(item)
    return out


def _learn_unseen(
    model: Dict[str, Any],
    context_newest_first: List[Dict[str, Any]],
    unseen_newest_first: List[Dict[str, Any]],
    catalog: EventCatalog,
) -> Dict[str, Any]:
    unseen_ids = {_history_id(r) for r in unseen_newest_first}
    history = [
        r
        for r in sort_mixed_oldest_first(context_newest_first)
        if _history_id(r) not in unseen_ids
    ]
    for row in sort_mixed_oldest_first(unseen_newest_first):
        learn_record(model, history, row, catalog)
        history.append(row)
    return model


def infer_device(
    device_no: str,
    created_non_appointment: bool = False,
    mutation: Optional[str] = None,
    created_record: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    按 mutation 学习后推理。

    none 只推理；create 用通知载荷增量学习；rebuild 按窗内近 1000 条重建。
    无当前版本模型且满 30 条时先首训。
    """
    dn = str(device_no or "").strip()
    if not dn:
        raise ValueError("deviceNo 不能为空")
    mut = resolve_mutation(mutation, created_non_appointment)
    catalog = EventCatalog.load()
    try:
        gate, gate_pages = count_non_appointment_gate(dn, catalog)
    except MlWindowError:
        return _not_ready("ml_window_missing", 0)
    if gate < MIN_NON_APPT:
        return _not_ready("insufficient_samples", gate)

    learned = False
    try:
        with device_lock(dn):
            model = _load_online(dn)
            meta = load_meta(dn)
            last_id = int((model or {}).get("lastHistoryId") or meta.get("lastLearnedHistoryId") or 0)
            last_start = int((model or {}).get("lastStartTime") or meta.get("lastLearnedStartTime") or 0)
            if model is not None:
                probe_window, _probe_count, _probe_pages = fetch_train_window(dn, catalog)
                model = _reject_if_dim_mismatch(model, catalog, probe_window, dn)

            if model is None or mut == "rebuild":
                model, window, count = _rebuild(dn, catalog)
                learned = model is not None
                if model is None:
                    return _not_ready("insufficient_samples", count, sample_digest(window))
            elif mut == "create":
                row = created_record
                if row is None:
                    return _not_ready("missing_created_row", gate)
                if not is_non_appointment_row(row, catalog):
                    window, count, _wp = fetch_train_window(dn, catalog)
                else:
                    hid = _history_id(row)
                    start = _start_time(row)
                    backfill = last_start > 0 and start > 0 and start < last_start
                    already = last_id > 0 and hid > 0 and hid <= last_id
                    if backfill:
                        logger.info("补记升级为重建 deviceNoLen=%d historyId=%d", len(dn), hid)
                        model, window, count = _rebuild(dn, catalog)
                        learned = model is not None
                        if model is None:
                            return _not_ready("insufficient_samples", count, sample_digest(window))
                    elif already:
                        window, count, _wp = fetch_train_window(dn, catalog)
                    else:
                        window, count, _wp = fetch_train_window(dn, catalog)
                        context = [r for r in window if _history_id(r) != hid]
                        model = _learn_unseen(model, context, [row], catalog)
                        _persist(dn, model)
                        learned = True
                        logger.info(
                            "增量学习 deviceNoLen=%d historyId=%d window=%d",
                            len(dn),
                            hid,
                            len(window),
                        )
            else:
                window, count, _wp = fetch_train_window(dn, catalog)

            # 推理 JSON 含关闭根；推演开关只影响 Go 推送过滤与前端卡面。
            raw_events = infer_online(model, window, catalog, now=int(time.time()))
            public_events: List[Dict[str, Any]] = []
            for item in raw_events:
                decorated = _decorate_item(item, catalog, int(item.get("eventId") or 0))
                if decorated:
                    public_events.append(decorated)
            public_events.sort(key=lambda x: int(x.get("nextAt") or 0))
            alerts = build_alerts(raw_events)
            active_etas = _build_active_etas(
                non_appt=window,
                events=public_events,
                catalog=catalog,
            )
            digest = sample_digest(window)
    except MlWindowError:
        return _not_ready("ml_window_missing", 0)

    return {
        "ready": True,
        "reason": "",
        "sampleCount": count if count else gate,
        "events": public_events,
        "alerts": alerts,
        "activeEtas": active_etas,
        "samples": digest,
        "retrainStarted": False,
        "learned": learned,
        "mutation": mut,
        "gatePages": gate_pages,
    }
