"""邮件工具：检索（只读）、草拟回复（草稿）、发送（写操作）。"""
from __future__ import annotations

import uuid

from db.database import get_conn


def search_mail(args: dict) -> dict:
    keyword = f"%{args['keyword']}%"
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT id, sender, subject, intent FROM emails
               WHERE subject LIKE ? OR body LIKE ?
               ORDER BY id LIMIT 20""",
            [keyword, keyword],
        ).fetchall()
        return {"count": len(rows),
                "mails": [dict(r) for r in rows]}


def draft_reply(args: dict) -> dict:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO reply_drafts (email_id, content, status) VALUES (?, ?, 'draft')",
            [args["email_id"], args["content"]],
        )
        conn.commit()
        return {"draft_id": cur.lastrowid, "email_id": args["email_id"],
                "status": "draft"}


def send_mail(args: dict) -> dict:
    from ingestion.factory import get_smtp_sender
    email_id = args.get("email_id")

    # 主题：关联原邮件主题并加“回复：”前缀，否则用默认主题
    subject = "智能回复"
    if email_id:
        with get_conn() as conn:
            row = conn.execute(
                "SELECT subject FROM emails WHERE id=?",
                [email_id],
            ).fetchone()
        if row and row["subject"]:
            subject = f"回复：{row['subject']}"

    # 配置真实 SMTP 时实际发送，否则回退 Mock（离线可演示）
    sender = get_smtp_sender()
    if sender is not None:
        message_id = sender.send(args["to"], subject, args["content"])
        status = "sent(via SMTP)"
    else:
        message_id = f"<{uuid.uuid4().hex}@mock-mail.local>"
        status = "sent(via mock SMTP)"

    with get_conn() as conn:
        conn.execute(
            "UPDATE reply_drafts SET status='sent' WHERE email_id=?",
            [email_id],
        )
        conn.commit()
    return {"message_id": message_id, "to": args["to"], "status": status}
