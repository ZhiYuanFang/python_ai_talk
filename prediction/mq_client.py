"""
Pro 延时叫醒 HTTP 发布

业务说明：
对齐 Go eventkit HTTP 管理 API：交换机 voice.delayed，routing key voice.predict.imminent.fire。
"""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from prediction.settings import mq_http_api_base, mq_password, mq_user

logger = logging.getLogger(__name__)

DELAYED_EXCHANGE = "voice.delayed"
ROUTING_FIRE = "voice.predict.imminent.fire"


def publish_delayed(delay_ms: int, payload: dict[str, Any]) -> None:
    """向 voice.delayed 投递延时消息；失败抛错由调用方记日志。"""
    base = mq_http_api_base()
    if not base:
        raise RuntimeError("未配置 MQ_HTTP_API_BASE")
    if delay_ms < 0:
        delay_ms = 0
    body = {
        "properties": {"headers": {"x-delay": delay_ms}},
        "routing_key": ROUTING_FIRE,
        "payload": json.dumps(payload, ensure_ascii=False),
        "payload_encoding": "string",
    }
    url = f"{base}/exchanges/%2F/{DELAYED_EXCHANGE}/publish"
    with httpx.Client(timeout=5.0) as client:
        resp = client.post(url, json=body, auth=(mq_user(), mq_password()))
        if resp.status_code >= 300:
            raise RuntimeError(f"MQ publish HTTP {resp.status_code}")
