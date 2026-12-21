"""固定窗口内存限流（对应优化方案 F）。"""
from __future__ import annotations

import time

# 每个 IP 每窗口最大请求数
DEFAULT_LIMIT = 120
WINDOW = 60.0
_buckets: dict[str, tuple[float, int]] = {}


def check(ip: str, limit: int = DEFAULT_LIMIT) -> bool:
    now = time.time()
    start, count = _buckets.get(ip, (now, 0))
    if now - start >= WINDOW:
        start, count = now, 0
    count += 1
    _buckets[ip] = (start, count)
    return count <= limit
