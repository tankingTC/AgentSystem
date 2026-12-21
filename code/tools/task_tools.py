"""待办任务工具（写操作，需人工确认）。"""
from __future__ import annotations

from db.database import get_conn

VALID_STATUS = ("pending", "in_progress", "done")


def create_task(args: dict) -> dict:
    from tools.constraints import is_duplicate_task
    if is_duplicate_task(args.get("email_id", -1), args["task"]):
        return {"status": "duplicate_skipped", "task": args["task"]}
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO todos
               (email_id, task, owner, deadline_raw, deadline_iso,
                status, source)
               VALUES (?, ?, ?, ?, ?, 'pending', 'agent')""",
            [args.get("email_id"), args["task"], args.get("owner"),
             args.get("deadline_raw"), args.get("deadline_iso")],
        )
        conn.commit()
        return {"task_id": cur.lastrowid, "task": args["task"],
                "deadline_iso": args.get("deadline_iso"), "status": "created"}


def update_task_status(args: dict) -> dict:
    new_status = args["status"]
    if new_status not in VALID_STATUS:
        raise ValueError(f"非法任务状态: {new_status}")
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE todos SET status=? WHERE id=? AND source='agent'",
            [new_status, args["task_id"]],
        )
        if cur.rowcount == 0:
            raise ValueError(f"待办不存在: {args['task_id']}")
        conn.commit()
        return {"task_id": args["task_id"], "status": new_status}
