"""待办去重与日程冲突检测（对应优化方案 E）。"""
from __future__ import annotations

from db.database import get_conn


def _jaccard(a: str, b: str) -> float:
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def is_duplicate_task(email_id: int, task: str,
                      threshold: float = 0.72) -> bool:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT task FROM todos WHERE email_id=? AND source='agent'",
            [email_id]).fetchall()
    for r in rows:
        if r["task"] == task or _jaccard(r["task"], task) >= threshold:
            return True
    return False


def find_conflict(start_time: str, end_time: str | None = None,
                  exclude_id: int | None = None) -> dict | None:
    """返回时间重叠的既有日程；仅按 ISO 字符串比较，同格式下字典序即时间序。"""
    stop = end_time or start_time
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM calendar_events").fetchall()
    for r in rows:
        if exclude_id and r["id"] == exclude_id:
            continue
        ev_start = r["start_time"]
        ev_stop = r["end_time"] or ev_start
        # 区间重叠判定
        if ev_start < stop and start_time < ev_stop:
            return dict(r)
    return None
