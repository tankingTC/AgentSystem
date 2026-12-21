"""邮件解析：正文清洗、结构化入库（对应论文 5.2）。"""
from __future__ import annotations

import re

from db.database import get_conn
from ingestion.models import Email


def clean_body(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def parse_and_store(email: Email, gold: dict | None = None) -> None:
    """将邮件写入 emails 表，同时保留金标准列用于实验对比。"""
    gold = gold or {}
    gold_todos = gold.get("todos", [])
    with get_conn() as conn:
        conn.execute(
            """INSERT OR REPLACE INTO emails
               (id, sender, subject, body, recv_date, gold_intent, status)
               VALUES (?, ?, ?, ?, ?, ?, 'received')""",
            [
                email.id, email.sender, email.subject,
                clean_body(email.body), email.recv_date,
                gold.get("intent"),
            ],
        )
        # 金标准待办单独落库，source='gold'，与系统预测区分
        for t in gold_todos:
            conn.execute(
                """INSERT INTO todos
                   (email_id, task, deadline_raw, deadline_iso,
                    gold_deadline_iso, status, source)
                   VALUES (?, ?, ?, ?, ?, 'pending', 'gold')""",
                [
                    email.id, t.get("task"), t.get("deadline_raw"),
                    t.get("deadline_iso"), t.get("deadline_iso"),
                ],
            )
        conn.commit()
