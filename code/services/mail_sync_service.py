# -*- coding: utf-8 -*-
"""邮件同步服务：从真实 IMAP 账户拉取邮件，按 UID 去重入库并自动分类。

- 仅插入该账户下尚未入库的 message_uid，已存在的跳过，实现增量同步
- 新邮件入库时调用统一分类器生成基础意图（分类失败置空，不阻断同步）
- 每个账户独立捕获异常，单账户失败不影响其他账户
- 同步完成回写 last_sync_at；无真实账户时调用方自然得到空结果
"""
from __future__ import annotations

from db.database import get_conn
from ingestion.models import Email


def _build_adapter(acc: dict):
    from ingestion.imap_adapter import ImapMailAdapter
    return ImapMailAdapter(
        acc["imap_host"], acc["email_addr"], acc["auth_code"],
        port=acc["imap_port"], use_ssl=bool(acc["imap_ssl"]))


def sync_account(account_id: int) -> dict:
    """同步单个账户，返回拉取/新增/跳过数量或错误信息。"""
    from services.account_service import get_raw_account
    acc = get_raw_account(account_id)
    if acc is None:
        return {"account_id": account_id, "ok": False, "error": "账户不存在"}
    if not acc["enabled"]:
        return {"account_id": account_id, "ok": False, "error": "账户已停用"}

    try:
        adapter = _build_adapter(acc)
        fetched = adapter.fetch_all()
    except Exception as exc:  # 网络/认证失败：返回错误而非抛出
        return {"account_id": account_id, "ok": False, "error": str(exc)}

    inserted = 0
    skipped = 0
    with get_conn() as conn:
        known = {
            r["message_uid"]
            for r in conn.execute(
                "SELECT message_uid FROM emails WHERE account_id=?",
                [account_id])
        }
        for m in fetched:
            uid = adapter.uid_map.get(m.id)
            if uid in known:
                skipped += 1
                continue
            intent = _classify(m)
            conn.execute(
                """INSERT INTO emails
                   (sender, subject, body, recv_date, intent, status,
                    account_id, message_uid, folder)
                   VALUES (?, ?, ?, ?, ?, 'received', ?, ?, 'INBOX')""",
                [m.sender, m.subject, m.body, m.recv_date, intent,
                 account_id, uid])
            inserted += 1
        conn.execute(
            "UPDATE mail_accounts SET last_sync_at="
            "datetime('now','localtime') WHERE id=?",
            [account_id])
        conn.commit()

    return {"account_id": account_id, "ok": True, "fetched": len(fetched),
            "inserted": inserted, "skipped": skipped}


def _classify(m) -> str | None:
    """对新邮件做基础意图分类，任何异常都降级为空标签。"""
    try:
        from intelligence.classifier import classify_intent
        email_obj = Email(
            id=m.id, sender=m.sender, subject=m.subject,
            body=m.body, recv_date=m.recv_date, attachments=m.attachments)
        intent, _conf = classify_intent(email_obj)
        return intent
    except Exception:
        return None


def sync_all() -> list[dict]:
    """同步全部启用账户（手动触发，不做后台定时）。"""
    from services.account_service import list_accounts
    return [sync_account(a["id"]) for a in list_accounts()]
