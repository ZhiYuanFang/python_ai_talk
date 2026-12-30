"""
prediction 出站 history / voice 内部 HTTP

业务说明：
写回成功后 Refresh Live Activity；切轨带 wxId 时通知 voice after-write 补发。
满 24 小时异步重训成功后通知 voice 做二次写回；本模块不写 Pro Redis。
"""

from __future__ import annotations

import logging

import httpx

from prediction.settings import history_service_url, internal_secret, voice_service_url

logger = logging.getLogger(__name__)

_SECRET_HEADER = "X-Device-Gateway-Internal-Secret"


def refresh_live_activity(device_no: str) -> None:
    base = history_service_url()
    secret = internal_secret()
    if not base or not secret:
        logger.warning("跳过 LA Refresh：未配置 HISTORY_SERVICE_URL 或内部密钥")
        return
    url = f"{base}/history/internal/api/live-activity/refresh"
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(
                url,
                json={"deviceNo": device_no},
                headers={_SECRET_HEADER: secret},
            )
            if resp.status_code >= 300:
                logger.warning("LA Refresh HTTP=%d deviceNoLen=%d", resp.status_code, len(device_no))
    except Exception as exc:
        logger.warning("LA Refresh 失败 deviceNoLen=%d err=%s", len(device_no), exc)


def notify_retrain_done(device_no: str, ok: bool, reason: str = "") -> None:
    """异步重训结束后通知 voice；失败不得冒充成功回调。"""
    base = voice_service_url()
    secret = internal_secret()
    if not base or not secret:
        logger.warning("跳过 retrain-done：未配置 VOICE_SERVICE_URL 或内部密钥")
        return
    url = f"{base}/voice/internal/api/predict/pro/retrain-done"
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(
                url,
                json={"deviceNo": device_no, "ok": bool(ok), "reason": str(reason or "")},
                headers={_SECRET_HEADER: secret},
            )
            if resp.status_code >= 300:
                logger.warning(
                    "retrain-done HTTP=%d deviceNoLen=%d",
                    resp.status_code,
                    len(device_no),
                )
            else:
                logger.info(
                    "retrain-done 已回调 deviceNoLen=%d ok=%s",
                    len(device_no),
                    bool(ok),
                )
    except Exception as exc:
        logger.warning("retrain-done 失败 deviceNoLen=%d err=%s", len(device_no), exc)


def notify_after_write(device_no: str, wx_id: int) -> None:
    if wx_id <= 0:
        return
    base = voice_service_url()
    secret = internal_secret()
    if not base or not secret:
        logger.warning("跳过 after-write：未配置 VOICE_SERVICE_URL 或内部密钥")
        return
    url = f"{base}/voice/internal/api/predict/pro/after-write"
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(
                url,
                json={"deviceNo": device_no, "wxId": wx_id},
                headers={_SECRET_HEADER: secret},
            )
            if resp.status_code >= 300:
                logger.warning("after-write HTTP=%d deviceNoLen=%d", resp.status_code, len(device_no))
    except Exception as exc:
        logger.warning("after-write 失败 deviceNoLen=%d err=%s", len(device_no), exc)
