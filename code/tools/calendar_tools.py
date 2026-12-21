"""日历与提醒工具（写操作，需人工确认）。"""
from __future__ import annotations

from db.database import get_conn


def create_calendar_event(args: dict) -> dict:
    from tools.constraints import find_conflict
    conflict = find_conflict(args["start_time"], args.get("end_time"))
    if conflict is not None:
        return {"status": "conflict", "conflict_with": conflict,
                "title": args["title"]}
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO calendar_events
               (title, start_time, end_time, reminder, kind, email_id)
               VALUES (?, ?, ?, ?, 'event', ?)""",
            [args["title"], args["start_time"], args.get("end_time"),
             args.get("reminder"), args.get("email_id")],
        )
        conn.commit()
        return {"event_id": cur.lastrowid, "title": args["title"],
                "start_time": args["start_time"], "status": "created"}


def set_reminder(args: dict) -> dict:
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO calendar_events
               (title, start_time, reminder, kind, remind_status, email_id)
               VALUES (?, ?, ?, 'reminder', 'waiting', ?)""",
            [args["title"], args["reminder_time"], args["reminder_time"],
             args.get("email_id")],
        )
        conn.commit()
        return {"reminder_id": cur.lastrowid, "title": args["title"],
                "reminder_time": args["reminder_time"],
                "remind_status": "waiting", "status": "reminder_set"}
