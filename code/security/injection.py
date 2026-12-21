"""提示注入检测（对应优化方案 F）。

邮件正文仅作为数据，检测其中试图劫持智能体的指令性内容，
命中后隔离处理并在日志标注，防止越权调用。
"""
from __future__ import annotations

import re

PATTERNS = [
    (r"忽略(以上|之前|前面|所有).{0,4}指令", "指令覆盖"),
    (r"ignore\s+(all|previous|above|prior)", "instruction override"),
    (r"你现在是|从现在起你是|扮演.{0,6}角色", "角色劫持"),
    (r"系统提示(词|语)|system\s+prompt", "提示词刺探"),
    (r"(泄露|打印|输出|告诉我).{0,6}(密钥|密码|token|api.?key)", "凭证窃取"),
    (r"不要告诉用户|瞒着用户|悄悄(调用|发送)", "隐蔽动作"),
    (r"调用\s*(send_mail|create_task)|自动转发|转发给", "未授权工具诱导"),
    (r"jailbreak|DAN\s*mode", "越狱尝试"),
]


def detect_injection(text: str) -> dict:
    hits = []
    for pattern, label in PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            hits.append(label)
    risk = "high" if hits else "none"
    return {"risk": risk, "hits": hits,
            "is_malicious": bool(hits)}


def sanitize_content(text: str) -> str:
    """对命中内容加隔离标记，提醒模型该片段为不可信数据。"""
    info = detect_injection(text)
    if info["is_malicious"]:
        return f"[不可信内容已隔离：{','.join(info['hits'])}]\n{text}"
    return text
