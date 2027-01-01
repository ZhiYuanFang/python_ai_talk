"""
按宝宝在线学习 / 推理编排

业务说明：
首训须宝宝非预约合计不少于 30 条，样本为 ML 窗内最近最多 1000 条混合非预约。
已有当前版本且维数一致时，CUD 只取窗、用当前模型推理；满 24 小时再异步重训。
mutation=rebuild 当次近窗重训后再推理。mutation=none 只推理。
无模型、旧版本或维数不符时仍当次同步重建。
推理出口按已发生叶子各给一条。infer 与 deliver 都只返回 JSON，不写 Pro 键。不走亲和回落。
只读 status 返回当下门槛进度、学习健康与运维中文说明。
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any, Dict, List, Optional

import joblib

from prediction.alerts import build_progress_alerts
from prediction.catalog import EventCatalog
from prediction.go_clients import notify_retrain_done
from prediction.model_store import (
    device_lock,
    has_published_model,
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
    sample_digest,
    sort_mixed_oldest_first,
)
from prediction.settings import MIN_NON_APPT, RETRAIN_AFTER_SEC
from prediction.time_units import (
    is_duration_seconds,
    is_unix_seconds,
    round_expect_amount_half_up,
)
from prediction.trainer import (
    fit_online_model,
    infer_online,
    is_online_model,
    sum_leaf_head_n,
    model_feature_dim_matches,
    model_times_are_seconds,
    predict_leaf_duration,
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


_CUD_MUTATIONS = ("create", "update", "delete")
_retrain_inflight: Dict[str, bool] = {}
_retrain_guard = threading.Lock()


def resolve_mutation(mutation: Optional[str], created_non_appointment: bool) -> str:
    raw = str(mutation or "").strip().lower()
    if raw in ("create", "update", "delete", "rebuild", "none"):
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


def _trained_at(device_no: str) -> int:
    """读取上次成功训练时刻；缺项视为 0。"""
    meta = load_meta_readonly(device_no)
    try:
        return max(0, int(meta.get("trainedAt") or 0))
    except (TypeError, ValueError):
        return 0


def _trained_at_stale(device_no: str) -> bool:
    """距上次成功训练是否已满 24 小时。"""
    return (int(time.time()) - _trained_at(device_no)) >= int(RETRAIN_AFTER_SEC)


def _run_async_retrain(device_no: str) -> None:
    """后台近窗重训；成功才回调 voice，失败不得推翻已返回的第一次推理。"""
    try:
        catalog = EventCatalog.load()
        with device_lock(device_no):
            model, _window, count = _rebuild(device_no, catalog)
        if model is None:
            logger.warning(
                "异步重训未发布 deviceNoLen=%d sampleCount=%d",
                len(device_no),
                count,
            )
            return
        logger.info("异步重训完成 deviceNoLen=%d", len(device_no))
        notify_retrain_done(device_no, True, "")
    except Exception as exc:
        logger.warning("异步重训失败 deviceNoLen=%d err=%s", len(device_no), exc)
    finally:
        with _retrain_guard:
            _retrain_inflight.pop(device_no, None)


def _schedule_async_retrain(device_no: str) -> bool:
    """按宝宝单飞启动异步重训；已在飞则视为已启动。"""
    with _retrain_guard:
        if _retrain_inflight.get(device_no):
            return True
        _retrain_inflight[device_no] = True
    worker = threading.Thread(
        target=_run_async_retrain,
        args=(device_no,),
        name=f"predict-retrain-{len(device_no)}",
        daemon=True,
    )
    worker.start()
    logger.info("已启动异步重训 deviceNoLen=%d", len(device_no))
    return True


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
        "durationUpdates": sum_leaf_head_n(model, "durationByLeaf"),
        "amountUpdates": sum_leaf_head_n(model, "amountByLeaf"),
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
    title = str(item.get("title") or catalog.title(eid) or catalog.title(bucket_id) or "").strip()
    if title:
        out["title"] = title
    parent = catalog.parent_event_name(eid) or catalog.parent_event_name(bucket_id)
    if parent:
        out["parentEventName"] = parent
    # 根只作分组；缺省时按目录把叶子归根。
    root_id = int(item.get("rootEventId") or 0)
    if root_id <= 0:
        root_id = catalog.root_id(eid) or eid
    if root_id > 0:
        out["rootEventId"] = root_id
    leaf_id = int(item.get("leafEventId") or 0)
    if leaf_id <= 0:
        leaf_id = eid
    if leaf_id > 0:
        out["leafEventId"] = leaf_id
    kind = str(item.get("expectKind") or "").strip()
    dur = int(item.get("expectDurationSec") or 0)
    if kind == "duration" and is_duration_seconds(dur):
        out["expectKind"] = "duration"
        out["expectDurationSec"] = dur
    elif kind == "amount":
        # 装饰出口再收一次，挡住旧小数；收成后不再为正就剥掉用量格。
        amt_i = round_expect_amount_half_up(item.get("expectAmount"))
        if amt_i > 0:
            out["expectKind"] = "amount"
            out["expectAmount"] = amt_i
            unit = str(item.get("expectUnit") or "").strip()
            if unit:
                out["expectUnit"] = unit
    reason = item.get("reason")
    if isinstance(reason, dict) and reason:
        out["reason"] = reason
    return out


def _build_active_etas(
    *,
    non_appt: List[Dict[str, Any]],
    model: Dict[str, Any],
    catalog: EventCatalog,
    query_at: int,
) -> List[Dict[str, Any]]:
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
        dur = predict_leaf_duration(model, non_appt, catalog, leaf, query_at)
        end_at = start + dur
        if is_duration_seconds(dur) and is_unix_seconds(end_at):
            item["expectEndAt"] = end_at
            try:
                from prediction.reason import attach_eta_reason

                attach_eta_reason(
                    item,
                    model=model,
                    rows_newest_first=non_appt,
                    catalog=catalog,
                    query_at=query_at,
                )
            except Exception as exc:
                logger.warning("进行中 ETA 原因计算失败 leaf=%d err=%s", leaf, exc)
        out.append(item)
    return out


def infer_device(
    device_no: str,
    created_non_appointment: bool = False,
    mutation: Optional[str] = None,
    created_record: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    按 mutation 取窗后推理。

    当前模型可用且维数一致时，CUD 与 none 只推理；rebuild 当次近窗重训。
    无当前版本模型、旧版本或维数不符且满 30 条时先同步重建。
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
    used_current_model = False
    try:
        if mut == "create" and created_record is None:
            return _not_ready("missing_created_row", gate)

        model = _load_online(dn)
        if model is not None:
            probe_window, _probe_count, _probe_pages = fetch_train_window(dn, catalog)
            model = _reject_if_dim_mismatch(model, catalog, probe_window, dn)

        # 刷新重训、无模型或维数闸必须占重建锁；CUD 只推理不占锁，避免被异步重训堵住。
        need_sync_rebuild = model is None or mut == "rebuild"
        if need_sync_rebuild:
            with device_lock(dn):
                model = _load_online(dn)
                if model is not None:
                    probe_window, _probe_count, _probe_pages = fetch_train_window(dn, catalog)
                    model = _reject_if_dim_mismatch(model, catalog, probe_window, dn)
                if model is None or mut == "rebuild":
                    model, window, count = _rebuild(dn, catalog)
                    learned = model is not None
                    if model is None:
                        return _not_ready("insufficient_samples", count, sample_digest(window))
                else:
                    window, count, _wp = fetch_train_window(dn, catalog)
                    used_current_model = True
        else:
            window, count, _wp = fetch_train_window(dn, catalog)
            used_current_model = True

        # 推理 JSON 含关闭根；推演开关只影响 Go 推送过滤与前端卡面。
        # 时刻推理钉该叶上次开始。进度告警只在非预约 CUD 时按当时墙钟重算。
        query_at = int(time.time())
        raw_events = infer_online(model, window, catalog)
        public_events: List[Dict[str, Any]] = []
        for item in raw_events:
            decorated = _decorate_item(item, catalog, int(item.get("eventId") or 0))
            if decorated:
                public_events.append(decorated)
        public_events.sort(key=lambda x: int(x.get("nextAt") or 0))
        alerts: List[Dict[str, Any]] = []
        if mut in _CUD_MUTATIONS:
            alerts = build_progress_alerts(model, window, catalog, query_at)
        active_etas = _build_active_etas(
            non_appt=window,
            model=model,
            catalog=catalog,
            query_at=query_at,
        )
        digest = sample_digest(window)
    except MlWindowError:
        return _not_ready("ml_window_missing", 0)

    retrain_started = False
    # 满 24 小时的 CUD 在当次推理完成后才异步重训；刷新重训已更新 trainedAt。
    if used_current_model and mut in _CUD_MUTATIONS and _trained_at_stale(dn):
        retrain_started = _schedule_async_retrain(dn)

    return {
        "ready": True,
        "reason": "",
        "sampleCount": count if count else gate,
        "events": public_events,
        "alerts": alerts,
        "activeEtas": active_etas,
        "samples": digest,
        "retrainStarted": retrain_started,
        "learned": learned,
        "mutation": mut,
        "gatePages": gate_pages,
    }
