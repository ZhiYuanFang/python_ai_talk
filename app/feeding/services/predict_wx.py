"""
预测问答当前请求的 wxId

业务说明：
意图路由入口写入；speak_predict 读取后传给 Go 内部 GET。
talk 不按 Pro 权益自行改轨。
"""

from contextvars import ContextVar
from typing import Optional

_predict_wx_id: ContextVar[int] = ContextVar("predict_wx_id", default=0)


def set_predict_wx_id(wx_id: Optional[int]) -> None:
    try:
        n = int(wx_id) if wx_id is not None else 0
    except (TypeError, ValueError):
        n = 0
    _predict_wx_id.set(n if n > 0 else 0)


def get_predict_wx_id() -> int:
    try:
        n = int(_predict_wx_id.get() or 0)
    except (TypeError, ValueError):
        return 0
    return n if n > 0 else 0
