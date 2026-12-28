"""
按宝宝在线学习 / 推理编排

业务说明：
首训须宝宝非预约合计不少于 30 条，样本为最近最多 100 条混合非预约。
新增逐条 partial_fit；改删与补记按近 100 条重建。
推理出口仍按今日桶。本服务不写 Go Redis，也不走亲和回落。
只读 status 返回当下门槛进度、学习健康与运维中文说明。
"""

from __future__ import annotations

import json
import logging
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

import joblib

from prediction.alerts import build_alerts
from prediction.catalog import EventCatalog
from prediction.model_store import (
    device_lock,
    end_retrain,
    has_published_model,
    load_meta,
    load_meta_readonly,
    load_published_model,
    published_model_path_readonly,
    publish_model,
    save_meta,
    try_begin_retrain,
)
from prediction.samples import (
    _end_time,
    _event_id,
    _event_number,
    _history_id,
    _start_time,
    count_non_appointment_gate,
    fetch_train_window,
    fetch_unseen_non_appointment,
    sample_digest,
    sort_mixed_oldest_first,
)
from prediction.settings import MIN_NON_APPT, internal_secret, voice_service_url
from prediction.trainer import (
    fit_online_model,
    infer_online,
    is_online_model,
    learn_record,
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


def _load_online(device_no: str) -> Optional[Dict[str, Any]]:
    if not has_published_model(device_no):
        return None
    model = load_published_model(device_no)
    if not is_online_model(model):
        logger.info("旧版模型作废，待首训 deviceNoLen=%d", len(device_no))
        return None
    return model


def _persist(device_no: str, model: Dict[str, Any]) -> None:
    publish_model(device_no, model, sidecar=True)
    save_meta(
        device_no,
        {
            "lastLearnedHistoryId": int(model.get("lastHistoryId") or 0),
            "lastLearnedStartTime": int(model.get("lastStartTime") or 0),
            "trainedAt": int(time.time()),
            "version": int(model.get("version") or 0),
            "createsSinceTrain": int(model.get("createsSinceTrain") or 0),
        },
    )


def _notify_retrain_done(device_no: str, ok: bool, reason: str) -> None:
    base = voice_service_url()
    secret = internal_secret()
    if not base or not secret:
        logger.warning("重训回调跳过：未配置 VOICE_SERVICE_URL 或内部密钥 deviceNoLen=%d", len(device_no))
        return
    payload = json.dumps(
        {"deviceNo": device_no, "ok": bool(ok), "reason": str(reason or "")},
        ensure_ascii=False,
    ).encode("utf-8")
    req = urllib.request.Request(
        base + "/voice/internal/api/predict/pro/retrain-done",
        data=payload,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Device-Gateway-Internal-Secret": secret,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            resp.read()
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        logger.warning("重训回调失败 deviceNoLen=%d err=%s", len(device_no), exc)


def _run_background_retrain(device_no: str) -> None:
    ok = False
    reason = ""
    try:
        catalog = EventCatalog.load()
        with device_lock(device_no):
            model, _window, count = _rebuild(device_no, catalog)
        ok = model is not None
        if not ok:
            reason = "insufficient_samples" if count < MIN_NON_APPT else "rebuild_failed"
    except Exception as exc:
        reason = str(exc)
        logger.warning("后台重训失败 deviceNoLen=%d err=%s", len(device_no), exc)
    finally:
        end_retrain(device_no)
        _notify_retrain_done(device_no, ok, reason)


def _maybe_start_retrain(device_no: str, model: Dict[str, Any]) -> bool:
    created = int(model.get("createsSinceTrain") or 0)
    if created < MIN_NON_APPT:
        return False
    if not try_begin_retrain(device_no):
        return True
    threading.Thread(
        target=_run_background_retrain,
        args=(device_no,),
        daemon=True,
        name="predict-retrain",
    ).start()
    return True


def _rebuild(device_no: str, catalog: EventCatalog) -> tuple[Optional[Dict[str, Any]], List[Dict[str, Any]], int]:
    window, count, pages = fetch_train_window(device_no, catalog)
    if len(window) < MIN_NON_APPT:
        return None, window, count
    model = fit_online_model(window, catalog)
    model["createsSinceTrain"] = 0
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
    last_id = int(model.get("lastHistoryId") or meta.get("lastLearnedHistoryId") or 0)
    last_start = int(model.get("lastStartTime") or meta.get("lastLearnedStartTime") or 0)
    health = {
        "intervalUpdates": _head_updates(model, "interval"),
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
        msg = "盘上仍是旧版按桶模型，尚未换成在线模型"
        if not sample_known:
            msg = f"{msg}。{unknown_tail}"
        return "legacy_model", msg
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
    """显式首训或重建：不足 30 条拒绝；成功后发布 version 3 模型。"""
    dn = str(device_no or "").strip()
    if not dn:
        raise ValueError("deviceNo 不能为空")
    catalog = EventCatalog.load()
    gate, _pages = count_non_appointment_gate(dn, catalog)
    if gate < MIN_NON_APPT:
        return {
            "ready": False,
            "trained": False,
            "reason": "insufficient_samples",
            "sampleCount": gate,
            "samples": [],
        }
    with device_lock(dn):
        model, window, count = _rebuild(dn, catalog)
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
    if eid <= 0 or next_at <= 0:
        return None
    out: Dict[str, Any] = {"eventId": eid, "nextAt": next_at}
    title = str(item.get("title") or catalog.title(bucket_id) or "").strip()
    if title:
        out["title"] = title
    parent = catalog.parent_event_name(bucket_id)
    if parent:
        out["parentEventName"] = parent
    if not catalog.is_merge_root(bucket_id):
        kind = str(item.get("expectKind") or "").strip()
        if kind == "duration" and int(item.get("expectDurationSec") or 0) > 0:
            out["expectKind"] = "duration"
            out["expectDurationSec"] = int(item["expectDurationSec"])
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
        if start <= 0:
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
            if dur > 0:
                item["expectEndAt"] = start + dur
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
) -> Dict[str, Any]:
    """
    按 mutation 学习后推理。

    none 只推理；create 增量学习；rebuild 近 100 条重建。
    无 version 3 模型且满 30 条时先首训。
    """
    dn = str(device_no or "").strip()
    if not dn:
        raise ValueError("deviceNo 不能为空")
    mut = resolve_mutation(mutation, created_non_appointment)
    catalog = EventCatalog.load()
    gate, gate_pages = count_non_appointment_gate(dn, catalog)
    if gate < MIN_NON_APPT:
        return _not_ready("insufficient_samples", gate)

    learned = False
    retrain_started = False
    with device_lock(dn):
        model = _load_online(dn)
        meta = load_meta(dn)
        if model is not None and "createsSinceTrain" not in model:
            model["createsSinceTrain"] = int(meta.get("createsSinceTrain") or 0)
        last_id = int((model or {}).get("lastHistoryId") or meta.get("lastLearnedHistoryId") or 0)
        last_start = int((model or {}).get("lastStartTime") or meta.get("lastLearnedStartTime") or 0)

        if model is None or mut == "rebuild":
            model, window, count = _rebuild(dn, catalog)
            learned = model is not None
            if model is None:
                return _not_ready("insufficient_samples", count, sample_digest(window))
        elif mut == "create":
            unseen, unseen_pages = fetch_unseen_non_appointment(dn, catalog, last_id)
            backfill = any(_start_time(r) < last_start for r in unseen) if last_start > 0 else False
            if backfill:
                logger.info("补记升级为重建 deviceNoLen=%d unseen=%d", len(dn), len(unseen))
                model, window, count = _rebuild(dn, catalog)
                learned = model is not None
                if model is None:
                    return _not_ready("insufficient_samples", count, sample_digest(window))
            elif unseen:
                window, count, win_pages = fetch_train_window(dn, catalog)
                model = _learn_unseen(model, window, unseen, catalog)
                model["createsSinceTrain"] = int(model.get("createsSinceTrain") or meta.get("createsSinceTrain") or 0) + len(unseen)
                _persist(dn, model)
                learned = True
                retrain_started = _maybe_start_retrain(dn, model)
                logger.info(
                    "增量学习 deviceNoLen=%d unseen=%d unseenPages=%d windowPages=%d",
                    len(dn),
                    len(unseen),
                    unseen_pages,
                    win_pages,
                )
            else:
                window, count, _wp = fetch_train_window(dn, catalog)
        else:
            window, count, _wp = fetch_train_window(dn, catalog)

        raw_events = infer_online(model, window, catalog)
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

    return {
        "ready": True,
        "reason": "",
        "sampleCount": count if count else gate,
        "events": public_events,
        "alerts": alerts,
        "activeEtas": active_etas,
        "samples": digest,
        "retrainStarted": bool(retrain_started),
        "learned": learned,
        "mutation": mut,
        "gatePages": gate_pages,
    }
