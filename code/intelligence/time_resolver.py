"""相对时间解析（对应论文 5.3）：以邮件接收日期为基准，把
"明天/本周五/下周三/月底/11月10日/今天16:30"等表达转换为标准日期时间。

无法确定的模糊表达返回 None，由上层回显给用户确认。
"""
from __future__ import annotations

import calendar
import re
from datetime import date, datetime, timedelta

WEEKDAY_CN = {"一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5, "日": 6, "天": 6}


def _parse_clock(text: str) -> tuple[int, int] | None:
    """提取一天中的时刻，返回 (hour, minute)。"""
    # 下班前：约定为 18:00
    if "下班" in text:
        return 18, 0

    # 数字形式 HH:MM（如 17:00、9:30）
    m = re.search(r"(\d{1,2})[:：](\d{2})", text)
    if m:
        return int(m.group(1)), int(m.group(2))

    # 中文钟点：上午/下午 + N 点（可带 N 分）
    m = re.search(r"(上午|下午|中午)?\s*(\d{1,2})\s*点(?:(\d{1,2})\s*分?)?", text)
    if m:
        period, hour, minute = m.groups()
        h = int(hour)
        if period == "下午" and h < 12:
            h += 12
        if period == "中午" and h < 12:
            h = 12 if h == 12 else h
        return h, int(minute) if minute else 0

    return None


def _resolve_date(raw: str, base: date) -> date | None:
    # 绝对日期：M月D日
    m = re.search(r"(\d{1,2})\s*月\s*(\d{1,2})\s*日", raw)
    if m:
        month, day = int(m.group(1)), int(m.group(2))
        year = base.year
        candidate = date(year, month, day)
        if candidate < base:  # 跨年场景：日期已过则归到下一年
            candidate = date(year + 1, month, day)
        return candidate

    if "月底" in raw:
        last_day = calendar.monthrange(base.year, base.month)[1]
        return date(base.year, base.month, last_day)

    # 下周X：以自然周（周一为起点）为本周X + 7 天
    m = re.search(r"下周([一二三四五六日天])", raw)
    if m:
        target = WEEKDAY_CN[m.group(1)]
        delta = target - base.weekday() + 7
        return base + timedelta(days=delta)

    # 本周X / 周X：自然周内的该工作日（可能已过，delta 为负）
    m = re.search(r"(?:本周)?周([一二三四五六日天])", raw)
    if m:
        target = WEEKDAY_CN[m.group(1)]
        delta = target - base.weekday()
        return base + timedelta(days=delta)

    if "明天" in raw:
        return base + timedelta(days=1)
    if "今天" in raw:
        return base

    return None


def resolve_time(raw: str, base_date: str | date) -> str | None:
    """主入口：返回 ISO 字符串（含时刻则带 T HH:MM），无法解析返回 None。"""
    if not raw:
        return None
    if isinstance(base_date, str):
        base = datetime.strptime(base_date, "%Y-%m-%d").date()
    else:
        base = base_date

    target_date = _resolve_date(raw, base)
    if target_date is None:
        return None

    clock = _parse_clock(raw)
    if clock is not None:
        h, minute = clock
        return f"{target_date.isoformat()}T{h:02d}:{minute:02d}"
    return target_date.isoformat()
