"""
预测时刻单位

业务说明：
机器学习训推与出口统一使用 unix 秒，与历史 startTime、预约 nextAt 同量级。
大于毫秒门槛的值按毫秒折秒；归一后仍不是秒级量级的时刻视为无效。
时长必须是秒级间隔，不得落到时刻量级。
"""

from __future__ import annotations

import math
from typing import Any

# 与 talk 查史一致：大于该门槛视为毫秒
MS_THRESHOLD = 1_000_000_000_000
# 今日 unix 秒为 10 位，落在 [1e9, 1e12)
UNIX_SEC_MIN = 1_000_000_000
UNIX_SEC_MAX = 1_000_000_000_000
# 间隔达到时刻量级即视为爆炸，而不是秒级时长
DURATION_SEC_MAX = 1_000_000_000


def normalize_unix_seconds(raw: Any) -> int:
    """把原始时刻归一成 unix 秒。无法归一返回 0。"""
    try:
        n = int(raw or 0)
    except (TypeError, ValueError):
        return 0
    if n <= 0:
        return 0
    if n > MS_THRESHOLD:
        n = n // 1000
    if UNIX_SEC_MIN <= n < UNIX_SEC_MAX:
        return n
    return 0


def is_unix_seconds(raw: Any) -> bool:
    """是否已是与当前纪元同量级的 unix 秒。"""
    try:
        n = int(raw or 0)
    except (TypeError, ValueError):
        return False
    return UNIX_SEC_MIN <= n < UNIX_SEC_MAX


def is_duration_seconds(raw: Any) -> bool:
    """是否为秒级正时长，而不是时刻量级。"""
    try:
        n = int(raw or 0)
    except (TypeError, ValueError):
        return False
    return 0 < n < DURATION_SEC_MAX


def round_expect_amount_half_up(raw: Any) -> int:
    """
    预估用量半档向上收成整数。

    禁止用内置 round()：银行家舍入会把 120.5 收成 120。
    收成后不再为正时返回 0，表示没有用量把握。
    """
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return 0
    if value <= 0 or math.isnan(value) or math.isinf(value):
        return 0
    rounded = int(math.floor(value + 0.5))
    return rounded if rounded > 0 else 0
