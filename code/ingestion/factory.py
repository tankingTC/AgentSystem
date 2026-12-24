# -*- coding: utf-8 -*-
"""邮件适配器工厂：多账户（账户表）优先，.env 单账户兜底，最终回退 Mock。

- 传入 account_id：返回该启用账户对应的 IMAP 适配器 / SMTP 发送器
- 未指定：优先账户表中第一个启用账户，其次 .env 配置，最后本地 Mock
- 任何真实凭据缺失时回退 MockMailAdapter，保证离线可演示
"""
from __future__ import annotations


def _adapter_from_account(acc: dict):
    from ingestion.imap_adapter import ImapMailAdapter
    return ImapMailAdapter(
        acc["imap_host"], acc["email_addr"], acc["auth_code"],
        port=acc["imap_port"], use_ssl=bool(acc["imap_ssl"]))


def _sender_from_account(acc: dict):
    from ingestion.smtp_sender import SmtpSender
    return SmtpSender(
        acc["smtp_host"], acc["email_addr"], acc["auth_code"],
        port=acc["smtp_port"], use_ssl=bool(acc["smtp_ssl"]))


def _first_enabled_account() -> dict | None:
    from db.database import get_conn
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM mail_accounts WHERE enabled=1 ORDER BY id LIMIT 1"
        ).fetchone()
    return dict(row) if row is not None else None


def get_mail_adapter(account_id: int | None = None):
    if account_id is not None:
        from services.account_service import get_raw_account
        acc = get_raw_account(int(account_id))
        if acc and acc["enabled"]:
            return _adapter_from_account(acc)

    acc = _first_enabled_account()
    if acc is not None:
        return _adapter_from_account(acc)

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


def get_smtp_sender(account_id: int | None = None):
    if account_id is not None:
        from services.account_service import get_raw_account
        acc = get_raw_account(int(account_id))
        if acc and acc["enabled"]:
            return _sender_from_account(acc)

    acc = _first_enabled_account()
    if acc is not None:
        return _sender_from_account(acc)

    from config import (MAIL_SOURCE, SMTP_AUTH_CODE, SMTP_HOST, SMTP_PORT,
                        SMTP_SSL, SMTP_USER)
    if (MAIL_SOURCE == "imap" and SMTP_HOST and SMTP_USER
            and SMTP_AUTH_CODE):
        from ingestion.smtp_sender import SmtpSender
        return SmtpSender(
            SMTP_HOST, SMTP_USER, SMTP_AUTH_CODE,
            port=SMTP_PORT, use_ssl=SMTP_SSL)
    return None
