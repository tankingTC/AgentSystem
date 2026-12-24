# -*- coding: utf-8 -*-
"""邮箱服务商预设：IMAP/SMTP 主机端口模板与后缀自动识别。

选择服务商或输入邮箱地址即可自动填充服务器参数，用户只需填写邮箱与授权码；
custom 允许手动填写。本模块只提供静态模板，不含任何凭据。
"""
from __future__ import annotations

# smtp_ssl=True 表示 SSL 直连（如 465）；False 表示 STARTTLS（如 587）
PROVIDERS: dict[str, dict] = {
    "qq": {
        "label": "QQ 邮箱", "domains": ["qq.com", "foxmail.com"],
        "imap_host": "imap.qq.com", "imap_port": 993, "imap_ssl": True,
        "smtp_host": "smtp.qq.com", "smtp_port": 465, "smtp_ssl": True,
    },
    "163": {
        "label": "网易 163 邮箱", "domains": ["163.com"],
        "imap_host": "imap.163.com", "imap_port": 993, "imap_ssl": True,
        "smtp_host": "smtp.163.com", "smtp_port": 465, "smtp_ssl": True,
    },
    "126": {
        "label": "网易 126 邮箱", "domains": ["126.com"],
        "imap_host": "imap.126.com", "imap_port": 993, "imap_ssl": True,
        "smtp_host": "smtp.126.com", "smtp_port": 465, "smtp_ssl": True,
    },
    "gmail": {
        "label": "Gmail", "domains": ["gmail.com"],
        "imap_host": "imap.gmail.com", "imap_port": 993, "imap_ssl": True,
        "smtp_host": "smtp.gmail.com", "smtp_port": 465, "smtp_ssl": True,
    },
    "outlook": {
        "label": "Outlook / 微软", "domains": ["outlook.com", "hotmail.com", "live.com"],
        "imap_host": "outlook.office365.com", "imap_port": 993, "imap_ssl": True,
        "smtp_host": "smtp.office365.com", "smtp_port": 587, "smtp_ssl": False,
    },
    "aliyun": {
        "label": "阿里邮箱", "domains": ["aliyun.com"],
        "imap_host": "imap.aliyun.com", "imap_port": 993, "imap_ssl": True,
        "smtp_host": "smtp.aliyun.com", "smtp_port": 465, "smtp_ssl": True,
    },
    "custom": {
        "label": "自定义", "domains": [],
        "imap_host": "", "imap_port": 993, "imap_ssl": True,
        "smtp_host": "", "smtp_port": 465, "smtp_ssl": True,
    },
}


def get_preset(key: str) -> dict:
    """返回单个服务商预设（key 无效时回退 custom）。"""
    return dict(PROVIDERS.get(key, PROVIDERS["custom"]))


def detect_provider(email_addr: str) -> str:
    """根据邮箱后缀识别服务商 key，无法识别返回 custom。"""
    addr = (email_addr or "").strip().lower()
    if "@" not in addr:
        return "custom"
    domain = addr.rsplit("@", 1)[1]
    for key, info in PROVIDERS.items():
        if key == "custom":
            continue
        if domain in info["domains"]:
            return key
    return "custom"


def provider_list() -> list[dict]:
    """返回前端可用的预设列表（含 key、中文名、后缀、主机端口）。"""
    result = []
    for key, info in PROVIDERS.items():
        item = {"key": key, "label": info["label"],
                "domains": info["domains"],
                "imap_host": info["imap_host"], "imap_port": info["imap_port"],
                "imap_ssl": info["imap_ssl"],
                "smtp_host": info["smtp_host"], "smtp_port": info["smtp_port"],
                "smtp_ssl": info["smtp_ssl"]}
        result.append(item)
    return result
