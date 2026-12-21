"""提醒服务：到点扫描、逾期判定与状态流转（对应论文 5.4 / 5.6）。

提醒与普通日程都存于 calendar_events，以 kind 区分：
- kind='event'    普通日程
- kind='reminder' 纯提醒，remind_status 为 waiting/fired/done

触发模型采用“页面/接口调用时按需扫描”，无需常驻进程：
每次获取概览先把到点的 waiting 置为 fired，再分组返回。
"""
from __future__ import annotations

from datetime import datetime

from db.database import get_conn


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%dT%H:%M")


def scan_due(now: str | None = None) -> list[dict]:
    """把到点（reminder <= now）的待触发提醒置为 fired，返回本次触发列表。"""
    now = now or now_iso()
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT * FROM calendar_events
               WHERE kind='reminder' AND remind_status='waiting'
                 AND reminder <= ?
               ORDER BY reminder""",
            [now],
        ).fetchall()
        for r in rows:
            conn.execute(
                """UPDATE calendar_events
                   SET remind_status='fired', fired_at=?
                   WHERE id=?""",
                [now, r["id"]],
            )
        conn.commit()
    return [dict(r) for r in rows]


def mark_done(reminder_id: int) -> int:
    """用户确认后标记完成，返回受影响行数。"""
    with get_conn() as conn:
        cur = conn.execute(
            """UPDATE calendar_events SET remind_status='done'
               WHERE id=? AND kind='reminder'""",
            [reminder_id],
        )
        conn.commit()
        return cur.rowcount


def get_overview(now: str | None = None) -> dict:
    """返回提醒分组与逾期待办；调用前先执行一次到点扫描。"""
    now = now or now_iso()
    scan_due(now)

    with get_conn() as conn:
        rows = conn.execute(
            """SELECT * FROM calendar_events WHERE kind='reminder'
               ORDER BY reminder"""
        ).fetchall()
        overdue_todos = conn.execute(
            """SELECT t.*, e.subject FROM todos t
               LEFT JOIN emails e ON e.id=t.email_id
               WHERE t.source='agent' AND t.status != 'done'
                 AND t.deadline_iso IS NOT NULL AND t.deadline_iso <= ?
               ORDER BY t.deadline_iso""",
            [now],
        ).fetchall()

    waiting, due, done = [], [], []
    for r in rows:
        item = dict(r)
        status = item["remind_status"]
        if status == "done":
            done.append(item)
        elif status == "fired":
            # 到点时间早于当前即已逾期
            item["is_overdue"] = item["reminder"] < now
            due.append(item)
        else:
            waiting.append(item)

    return {
        "now": now,
        "waiting": waiting,
        "due": due,
        "done": done,
        "overdue_todos": [dict(x) for x in overdue_todos],
        "counts": {
            "waiting": len(waiting),
            "due": len(due),
            "done": len(done),
            "overdue_todos": len(overdue_todos),
        },
    }
