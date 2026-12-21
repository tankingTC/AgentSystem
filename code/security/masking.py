"""敏感信息脱敏（对应优化方案 F）。

日志与界面对手机号、身份证、银行卡、密钥等模式化脱敏，
避免敏感数据经日志扩散。
"""
from __future__ import annotations

import re


def _mask_middle(m: re.Match, keep_head: int, keep_tail: int) -> str:
    s = m.group(0)
    return s[:keep_head] + "*" * (len(s) - keep_head - keep_tail) + s[-keep_tail:]


RULES = [
    (r"(?<!\d)1[3-9]\d{9}(?!\d)", lambda m: _mask_middle(m, 3, 2)),       # 手机号
    (r"(?<!\d)\d{17}[\dXx](?!\d)", lambda m: _mask_middle(m, 6, 4)),      # 身份证
    (r"(?<!\d)\d{16,19}(?!\d)", lambda m: _mask_middle(m, 4, 4)),         # 银行卡
    (r"sk-[A-Za-z0-9]{8,}", lambda m: "sk-" + "*" * 8),                   # 密钥
    (r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
     lambda m: re.sub(r"^[^@]+", lambda x: x.group(0)[0] + "***", m.group(0))),
]


def mask_text(text: str) -> str:
    if not text:
        return text
    for pattern, repl in RULES:
        text = re.sub(pattern, repl, text)
    return text
