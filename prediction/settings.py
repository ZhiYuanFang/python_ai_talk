"""
python-prediction 运行时配置

业务说明：
从环境变量读取 history/device/voice 基址、内部密钥、Redis/MQ 与宝宝模型目录。
命名与 docker-compose / .env.example 保持一致。
"""

import os
from pathlib import Path


def history_service_url() -> str:
    """history-service 同网基址，供拉取事件目录。"""
    return str(os.getenv("HISTORY_SERVICE_URL") or "").strip().rstrip("/")


def device_service_url() -> str:
    """device-service 同网基址，供内部读取预约 nextAt。"""
    return str(os.getenv("DEVICE_SERVICE_URL") or "").strip().rstrip("/")


def voice_service_url() -> str:
    """voice-service 同网基址，供切轨写回后 after-write 补发。"""
    return str(os.getenv("VOICE_SERVICE_URL") or "").strip().rstrip("/")


def internal_secret() -> str:
    """与 Go 内部调用同源的共享密钥。"""
    return str(os.getenv("DEVICE_GATEWAY_INTERNAL_SECRET") or "").strip()


def redis_url() -> str:
    """与 Go 共用的 Redis 地址；支持单机 URL 或逗号分隔集群节点。"""
    return str(os.getenv("REDIS_URL") or "").strip()


def mq_http_api_base() -> str:
    """RabbitMQ 管理 API 基址，与 Go MQ_HTTP_API_BASE 同源。"""
    return str(os.getenv("MQ_HTTP_API_BASE") or "").strip().rstrip("/")


def mq_user() -> str:
    return str(os.getenv("MQ_USER") or "guest").strip() or "guest"


def mq_password() -> str:
    return str(os.getenv("MQ_PASSWORD") or "guest").strip() or "guest"


def lead_seconds() -> int:
    """预测临近提前量，与 Go VOICE_PREDICT_IMMINENT_LEAD_SECONDS 同源。"""
    raw = str(os.getenv("VOICE_PREDICT_IMMINENT_LEAD_SECONDS") or "").strip()
    if not raw:
        return 300
    try:
        n = int(raw)
    except ValueError:
        return 300
    return n if n >= 0 else 300


def model_dir() -> Path:
    """按宝宝落盘的模型根目录；容器内默认 /data/predict-models。"""
    raw = str(os.getenv("PREDICT_MODEL_DIR") or "").strip()
    if raw:
        return Path(raw)
    return Path("data/predict-models")


# 开通/首训门槛：宝宝非预约合计
MIN_NON_APPT = 30
# 首训与改删重建：最近最多这么多条混合非预约
FIRST_TRAIN_WINDOW = 1000
# 距上次成功训练满这么多秒后，CUD 当次推理返回再异步重训
RETRAIN_AFTER_SEC = 86400
# 混合特征历史槽条数：容量上限，不是昼夜规则
FEATURE_TAPE = 32
LIST_PAGE_SIZE = 100
# 时刻样本改为覆盖该叶发生与 lastStart 中间状态后作废 version 12；仅当前版本可推理
MODEL_VERSION = 13
# 兼容旧引用：门槛仍是 30 条合计，不再表示按桶窗口
SAMPLE_WINDOW = MIN_NON_APPT
# 延时插件可表达的最大 delay（毫秒）
MAX_DELAY_MS = 4294967295
