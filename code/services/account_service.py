# -*- coding: utf-8 -*-
"""邮箱账户服务：账户 CRUD、启用开关、授权码脱敏与 IMAP 连接测试。

授权码仅在本地库保存；列表与回显一律脱敏。更新时若提交的是脱敏值或空值，
视为"未修改"，保留原授权码，避免掩码覆盖真实凭据。
"""
from __future__ import annotations

import imaplib

from db.database import get_conn
from ingestion import providers

# 允许写入的字段白名单（防止任意列注入）
_WRITABLE = ("label", "provider", "email_addr", "imap_host", "imap_port",
             "imap_ssl", "smtp_host", "smtp_port", "smtp_ssl", "enabled")


def mask_auth(code: str | None) -> str:
    """授权码脱敏：保留首尾各 2 位，中间打码。"""
    if not code:
        return ""
    if len(code) <= 4:
        return "*" * len(code)
    return code[:2] + "*" * (len(code) - 4) + code[-2:]


def _view(row) -> dict:
    d = dict(row)
    d["imap_ssl"] = bool(d["imap_ssl"])
    d["smtp_ssl"] = bool(d["smtp_ssl"])
    d["enabled"] = bool(d["enabled"])
    d["auth_code"] = mask_auth(d.get("auth_code"))
    d["provider_label"] = providers.get_preset(d["provider"])["label"]
    return d


def list_accounts() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM mail_accounts ORDER BY id"
        ).fetchall()
    return [_view(r) for r in rows]


def get_raw_account(account_id: int) -> dict | None:
    """读取含真实授权码的账户（仅用于连接/同步，不对外返回）。"""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM mail_accounts WHERE id=?", [account_id]
        ).fetchone()
    return dict(row) if row else None


def _apply_defaults(data: dict) -> dict:
    """provider 缺失时按后缀识别；预设服务商自动补齐主机端口。"""
    email_addr = (data.get("email_addr") or "").strip()
    provider = data.get("provider") or providers.detect_provider(email_addr)
    data["provider"] = provider
    preset = providers.get_preset(provider)
    # 前端未填的服务器字段用预设兜底
    if not data.get("imap_host"):
        data["imap_host"] = preset["imap_host"]
        data["imap_port"] = preset["imap_port"]
        data["imap_ssl"] = preset["imap_ssl"]
    if not data.get("smtp_host"):
        data["smtp_host"] = preset["smtp_host"]
        data["smtp_port"] = preset["smtp_port"]
        data["smtp_ssl"] = preset["smtp_ssl"]
    if not data.get("label"):
        data["label"] = preset["label"]
    return data


def _to_db_values(data: dict) -> dict:
    out = {}
    for key in _WRITABLE:
        if key in data:
            val = data[key]
            if key in ("imap_ssl", "smtp_ssl", "enabled"):
                val = 1 if bool(val) else 0
            if key in ("imap_port", "smtp_port"):
                val = int(val)
            out[key] = val
    return out


def create_account(data: dict, auth_code: str) -> int:
    data = _apply_defaults(dict(data))
    values = _to_db_values(data)
    with get_conn() as conn:
        cols = ", ".join(list(values) + ["auth_code"])
        placeholders = ", ".join(["?"] * (len(values) + 1))
        cur = conn.execute(
            f"INSERT INTO mail_accounts ({cols}) VALUES ({placeholders})",
            list(values.values()) + [auth_code],
        )
        conn.commit()
        return int(cur.lastrowid)


def update_account(account_id: int, data: dict, auth_code: str | None) -> bool:
    """更新账户。auth_code 为 None/空/脱敏值时保留原授权码。"""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM mail_accounts WHERE id=?", [account_id]
        ).fetchone()
        if row is None:
            return False
        data = _apply_defaults(dict(data))
        values = _to_db_values(data)
        if values:
            set_clause = ", ".join(f"{k}=?" for k in values)
            conn.execute(
                f"UPDATE mail_accounts SET {set_clause} WHERE id=?",
                list(values.values()) + [account_id],
            )
        # 仅当提交了新的、非脱敏的授权码时才更新
        if auth_code and "*" not in auth_code:
            conn.execute(
                "UPDATE mail_accounts SET auth_code=? WHERE id=?",
                [auth_code, account_id],
            )
        conn.commit()
    return True


def delete_account(account_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute(
            "DELETE FROM mail_accounts WHERE id=?", [account_id]
        )
        conn.commit()
        return cur.rowcount > 0


def test_connection(host: str, port: int, use_ssl: bool,
                    user: str, auth_code: str) -> dict:
    """用 IMAP login 验证凭据，返回 ok 与简要信息，不抛异常到外层。"""
    try:
        if use_ssl:
            client = imaplib.IMAP4_SSL(host, int(port), timeout=15)
        else:
            client = imaplib.IMAP4(host, int(port), timeout=15)
        with client:
            client.login(user, auth_code)
            typ, data = client.select("INBOX", readonly=True)
            count = data[0].decode() if typ == "OK" and data else "?"
        return {"ok": True, "message": f"连接成功，收件箱约 {count} 封邮件"}
    except imaplib.IMAP4.error as exc:
        return {"ok": False, "message": f"认证失败：{exc}"}
    except (OSError, TimeoutError) as exc:
        return {"ok": False, "message": f"网络连接失败：{exc}"}
