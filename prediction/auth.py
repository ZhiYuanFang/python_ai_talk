"""
内部接口密钥校验

业务说明：
train / infer / status / deliver 必须携带 X-Device-Gateway-Internal-Secret。
健康检查不走本校验。
"""

from fastapi import Header, HTTPException

from prediction.settings import internal_secret

_HEADER = "X-Device-Gateway-Internal-Secret"


def require_internal_secret(
    x_device_gateway_internal_secret: str | None = Header(
        default=None, alias=_HEADER
    ),
) -> None:
    """无密钥或密钥不匹配时拒绝内部 train/infer/status。"""
    expected = internal_secret()
    got = str(x_device_gateway_internal_secret or "").strip()
    if not expected or not got or got != expected:
        raise HTTPException(status_code=401, detail="内部接口未授权")
