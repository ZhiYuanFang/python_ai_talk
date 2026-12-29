"""
Pro 轨 Redis 读写与展示频道发布

业务说明：
键名与 Go cachekit builder 一致（全小写）。只写 Pro 键，不碰基础轨。
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from redis import Redis
from redis.cluster import ClusterNode, RedisCluster

from prediction.settings import redis_url

logger = logging.getLogger(__name__)

CHANNEL_PREDICT_PRO_NOTIFY = "app:predict:pro:notify"

_client: Any = None


def _normalize_segment(value: str) -> str:
    return str(value or "").strip().lower().replace(" ", "")


def pro_pending_key(device_no: str) -> str:
    return f"voice:predict:propending:{_normalize_segment(device_no)}"


def pro_eta_key(device_no: str) -> str:
    return f"voice:predict:proactiveeta:{_normalize_segment(device_no)}"


def pro_alerts_key(device_no: str) -> str:
    return f"voice:predict:proalerts:{_normalize_segment(device_no)}"


def pro_display_key(device_no: str) -> str:
    return f"voice:predict:prodisplay:{_normalize_segment(device_no)}"


def forecast_off_key(device_no: str) -> str:
    return f"voice:predict:forecastoff:{_normalize_segment(device_no)}"


def _parse_cluster_nodes(url: str) -> tuple[list[ClusterNode], Optional[str]]:
    raw = url.strip()
    password = None
    if raw.startswith("redis://") or raw.startswith("rediss://"):
        raw = raw.split("://", 1)[1]
    if "@" in raw:
        cred, raw = raw.rsplit("@", 1)
        if ":" in cred:
            password = cred.split(":", 1)[1] or None
        else:
            password = cred or None
    nodes: list[ClusterNode] = []
    for part in raw.split(","):
        hostport = part.strip().split("/", 1)[0]
        if not hostport:
            continue
        if ":" in hostport:
            host, port_s = hostport.rsplit(":", 1)
            try:
                port = int(port_s)
            except ValueError:
                port = 6379
        else:
            host, port = hostport, 6379
        nodes.append(ClusterNode(host, port))
    return nodes, password


def get_client() -> Any:
    """懒创建同步 Redis 客户端。"""
    global _client
    if _client is not None:
        return _client
    url = redis_url()
    if not url:
        raise RuntimeError("未配置 REDIS_URL")
    if "," in url:
        nodes, password = _parse_cluster_nodes(url)
        if not nodes:
            raise RuntimeError("REDIS_URL 未解析出集群节点")
        _client = RedisCluster(
            startup_nodes=nodes,
            password=password,
            decode_responses=True,
            socket_timeout=5,
            socket_connect_timeout=5,
        )
        return _client
    conn = url if "://" in url else f"redis://{url}"
    _client = Redis.from_url(
        conn,
        decode_responses=True,
        socket_timeout=5,
        socket_connect_timeout=5,
    )
    return _client


def get_json(key: str) -> Any:
    raw = get_client().get(key)
    if raw is None or str(raw).strip() == "":
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def set_json(key: str, value: Any) -> None:
    get_client().set(key, json.dumps(value, ensure_ascii=False))


def delete_key(key: str) -> None:
    get_client().delete(key)


def publish_display(payload: dict[str, Any]) -> None:
    get_client().publish(CHANNEL_PREDICT_PRO_NOTIFY, json.dumps(payload, ensure_ascii=False))
