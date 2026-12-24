"""日历网格构建：月视图 / 周视图的数据模型。

全部在服务端用标准库计算，不依赖前端脚本，离线模式同样可用。
事件按 ``start_time`` 的日期归入对应格子，会议（event）与提醒（reminder）
通过 ``kind`` 字段区分。
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from web.timefmt import parse_iso

WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def parse_anchor(date_str: str | None) -> date:
    """把 query 中的 YYYY-MM-DD 解析为锚点日期，非法或缺省回退到今天。"""
    if date_str:
        try:
            return datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
        except ValueError:
            pass
    return date.today()


def _normalize(ev) -> dict:
    """Row 转 dict，并预解析出归属日期与 HH:MM，便于模板直接使用。"""
    d = dict(ev)
    parsed = parse_iso(d.get("start_time"))
    if parsed:
        dtobj, has_time = parsed
        d["_day"] = dtobj.date()
        d["hm"] = f"{dtobj.hour:02d}:{dtobj.minute:02d}" if has_time else ""
    else:
        d["_day"] = None
        d["hm"] = ""
    return d


def _group_by_day(events) -> dict[date, list[dict]]:
    grouped: dict[date, list[dict]] = {}
    for raw in events:
        ev = _normalize(raw)
        if ev["_day"] is not None:
            grouped.setdefault(ev["_day"], []).append(ev)
    for day in grouped:
        grouped[day].sort(key=lambda e: e["start_time"])
    return grouped


def month_grid(anchor: date) -> list[list[date]]:
    """固定 6 行 × 7 列，首日按周一对齐，含前后月补位。"""
    first = anchor.replace(day=1)
    start = first - timedelta(days=first.weekday())
    return [[start + timedelta(days=w * 7 + d) for d in range(7)]
            for w in range(6)]


def week_grid(anchor: date) -> list[list[date]]:
    """锚点所在周（周一至周日），单行。"""
    monday = anchor - timedelta(days=anchor.weekday())
    return [[monday + timedelta(days=d) for d in range(7)]]


def _shift_month(anchor: date, delta: int) -> date:
    index = anchor.year * 12 + (anchor.month - 1) + delta
    year, month = divmod(index, 12)
    return date(year, month + 1, 1)


def calendar_model(events, view: str, anchor: date) -> dict:
    """组装模板所需的完整日历模型。"""
    view = view if view in ("month", "week") else "month"
    grouped = _group_by_day(events)
    today = date.today()

    if view == "week":
        grid_days = week_grid(anchor)
        mon = grid_days[0][0]
        sun = grid_days[0][-1]
        if mon.year != sun.year:
            title = f"{mon.year}年{mon.month}月{mon.day}日 – {sun.year}年{sun.month}月{sun.day}日"
        elif mon.month != sun.month:
            title = f"{mon.month}月{mon.day}日 – {sun.month}月{sun.day}日"
        else:
            title = f"{anchor.year}年{mon.month}月{mon.day}日 – {sun.day}日"
        prev_anchor = anchor - timedelta(weeks=1)
        next_anchor = anchor + timedelta(weeks=1)
    else:
        grid_days = month_grid(anchor)
        title = f"{anchor.year}年{anchor.month}月"
        prev_anchor = _shift_month(anchor, -1)
        next_anchor = _shift_month(anchor, 1)

    weeks: list[list[dict]] = []
    for week in grid_days:
        cells = []
        for d in week:
            cells.append({
                "date": d,
                "iso": d.isoformat(),
                "day_num": d.day,
                "is_today": d == today,
                "in_month": d.month == anchor.month,
                "events": grouped.get(d, []),
            })
        weeks.append(cells)

    return {
        "view": view,
        "anchor_iso": anchor.isoformat(),
        "title": title,
        "weekdays": WEEKDAYS,
        "weeks": weeks,
        "prev_iso": prev_anchor.isoformat(),
        "next_iso": next_anchor.isoformat(),
    }
