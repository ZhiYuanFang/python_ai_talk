"""
按宝宝模型落盘

业务说明：
当前已发布模型与 meta（已学到的 historyId）分文件。
重建或增量学习后原子替换。推理只加载当前已发布模型。
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
from pathlib import Path
from typing import Any, Dict, Optional

import joblib

from prediction.settings import model_dir

logger = logging.getLogger(__name__)

_SAFE = re.compile(r"[^A-Za-z0-9._-]+")
_locks: Dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()
_retrain_inflight: Dict[str, bool] = {}


def device_lock(device_no: str) -> threading.Lock:
    key = _safe_name(device_no)
    with _locks_guard:
        lock = _locks.get(key)
        if lock is None:
            lock = threading.Lock()
            _locks[key] = lock
        return lock


def _safe_name(device_no: str) -> str:
    raw = str(device_no or "").strip()
    name = _SAFE.sub("_", raw) or "unknown"
    return name[:180]


def baby_dir(device_no: str) -> Path:
    path = model_dir() / _safe_name(device_no)
    path.mkdir(parents=True, exist_ok=True)
    return path


def baby_dir_readonly(device_no: str) -> Path:
    """只读定位宝宝模型目录，不创建目录或文件。"""
    return model_dir() / _safe_name(device_no)


def published_model_path(device_no: str) -> Path:
    return baby_dir(device_no) / "model.joblib"


def sidecar_model_path(device_no: str) -> Path:
    return baby_dir(device_no) / "model.joblib.retrain"


def meta_path(device_no: str) -> Path:
    return baby_dir(device_no) / "meta.json"


def published_model_path_readonly(device_no: str) -> Path:
    return baby_dir_readonly(device_no) / "model.joblib"


def meta_path_readonly(device_no: str) -> Path:
    return baby_dir_readonly(device_no) / "meta.json"


def load_meta_readonly(device_no: str) -> Dict[str, Any]:
    """只读 meta；缺文件或损坏时返回空进度，不创建目录。"""
    path = meta_path_readonly(device_no)
    empty = {
        "lastLearnedHistoryId": 0,
        "lastLearnedStartTime": 0,
        "trainedAt": 0,
        "version": 0,
    }
    if not path.is_file():
        return empty
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except Exception as exc:
        logger.warning("meta 损坏 deviceNoLen=%d err=%s", len(device_no), exc)
    return empty


def load_meta(device_no: str) -> Dict[str, Any]:
    path = meta_path(device_no)
    if not path.is_file():
        return {
            "lastLearnedHistoryId": 0,
            "lastLearnedStartTime": 0,
            "trainedAt": 0,
            "version": 0,
        }
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except Exception as exc:
        logger.warning("meta 损坏 deviceNoLen=%d err=%s", len(device_no), exc)
    return {
        "lastLearnedHistoryId": 0,
        "lastLearnedStartTime": 0,
        "trainedAt": 0,
        "version": 0,
    }


def save_meta(device_no: str, meta: Dict[str, Any]) -> None:
    path = meta_path(device_no)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def has_published_model(device_no: str) -> bool:
    return published_model_path(device_no).is_file()


def load_published_model(device_no: str) -> Optional[Any]:
    path = published_model_path(device_no)
    if not path.is_file():
        return None
    return joblib.load(path)


def publish_model(device_no: str, model: Any, *, sidecar: bool) -> None:
    """sidecar=True 时先写旁路再原子替换当前模型。"""
    dest = published_model_path(device_no)
    if sidecar:
        side = sidecar_model_path(device_no)
        joblib.dump(model, side)
        os.replace(side, dest)
        return
    tmp = dest.with_suffix(".joblib.tmp")
    joblib.dump(model, tmp)
    os.replace(tmp, dest)


def try_begin_retrain(device_no: str) -> bool:
    key = _safe_name(device_no)
    with _locks_guard:
        if _retrain_inflight.get(key):
            return False
        _retrain_inflight[key] = True
        return True


def end_retrain(device_no: str) -> None:
    key = _safe_name(device_no)
    with _locks_guard:
        _retrain_inflight[key] = False
