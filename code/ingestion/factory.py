# -*- coding: utf-8 -*-
"""邮件适配器工厂：按 MAIL_SOURCE 选择真实 IMAP 或本地 Mock。

- MAIL_SOURCE=imap 且配置完整：返回真实 IMAP 适配器 / SMTP 发送器
- 其他情况（默认、未配置授权码）：回退到本地 JSON Mock，保证离线可演示
"""
from __future__ import annotations


def get_mail_adapter():
    from config import (IMAP_AUTH_CODE, IMAP_HOST, IMAP_PORT, IMAP_SSL,
                        IMAP_USER, MAIL_SOURCE)
    if (MAIL_SOURCE == "imap" and IMAP_HOST and IMAP_USER
            and IMAP_AUTH_CODE):
        from ingestion.imap_adapter import ImapMailAdapter
        return ImapMailAdapter(
            IMAP_HOST, IMAP_USER, IMAP_AUTH_CODE,
            port=IMAP_PORT, use_ssl=IMAP_SSL)
    from ingestion.mock_adapter import MockMailAdapter
    return MockMailAdapter()


def get_smtp_sender():
    from config import (MAIL_SOURCE, SMTP_AUTH_CODE, SMTP_HOST, SMTP_PORT,
                        SMTP_SSL, SMTP_USER)
    if (MAIL_SOURCE == "imap" and SMTP_HOST and SMTP_USER
            and SMTP_AUTH_CODE):
        from ingestion.smtp_sender import SmtpSender
        return SmtpSender(
            SMTP_HOST, SMTP_USER, SMTP_AUTH_CODE,
            port=SMTP_PORT, use_ssl=SMTP_SSL)
    return None
