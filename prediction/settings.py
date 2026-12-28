"""
python-prediction 运行时配置

业务说明：
从环境变量读取 history 基址、内部密钥与宝宝模型目录。
命名与 docker-compose / .env.example 保持一致。
"""

import os
from pathlib import Path


def history_service_url() -> str:
    """history-service 同网基址，供拉取 v2/list 与事件目录。"""
    return str(os.getenv("HISTORY_SERVICE_URL") or "").strip().rstrip("/")


def voice_service_url() -> str:
    """voice-service 同网基址，供重训完成后内部回调。"""
    return str(os.getenv("VOICE_SERVICE_URL") or "").strip().rstrip("/")


def internal_secret() -> str:
    """与 Go 内部调用同源的共享密钥。"""
    return str(os.getenv("DEVICE_GATEWAY_INTERNAL_SECRET") or "").strip()


def model_dir() -> Path:
    """按宝宝落盘的模型根目录；容器内默认 /data/predict-models。"""
    raw = str(os.getenv("PREDICT_MODEL_DIR") or "").strip()
    if raw:
        return Path(raw)
    return Path("data/predict-models")


# 开通/首训门槛：宝宝非预约合计
MIN_NON_APPT = 30
# 首训与改删重建：最近最多这么多条混合非预约
FIRST_TRAIN_WINDOW = 100
# 混合特征回看条数
FEATURE_LOOKBACK = 8
LIST_PAGE_SIZE = 100
MODEL_VERSION = 3
# 兼容旧引用：门槛仍是 30 条合计，不再表示按桶窗口
SAMPLE_WINDOW = MIN_NON_APPT
