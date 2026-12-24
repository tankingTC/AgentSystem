"""ISO 时间的友好化展示（服务端 Jinja 过滤器）。

- friendly：把 2026-11-04T18:00 转为 “11月4日 周四 18:00”，
  纯日期 2026-11-10 转为 “11月10日 周二”。
- relative：按服务器当前时间给出 已逾期/今天/明天/N天后 等相对标签。
前端动态渲染的对应实现见 app.js。
"""
from __future__ import annotations

from datetime import datetime

WEEK = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def parse_iso(value):
    if not value:
        return None
    text = str(value).strip()
    has_time = "T" in text
    try:
        return datetime.fromisoformat(text), has_time
    except ValueError:
        return None


def friendly(value):
    parsed = parse_iso(value)
    if not parsed:
        return value or ""
    dt, has_time = parsed
    wk = WEEK[dt.weekday()]
    if has_time:
        return f"{dt.month}月{dt.day}日 {wk} {dt.hour:02d}:{dt.minute:02d}"
    return f"{dt.month}月{dt.day}日 {wk}"


def relative(value):
    parsed = parse_iso(value)
    if not parsed:
        return ""
    dt, has_time = parsed
    today = datetime.now().date()
    diff = (dt.date() - today).days
    if diff < 0:
        return "已逾期"
    if diff == 0:
        if has_time and dt < datetime.now():
            return "已逾期"
        return "今天"
    if diff == 1:
        return "明天"
    return f"{diff}天后"
