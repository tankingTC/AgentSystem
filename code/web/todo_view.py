"""待办分组展示：按已逾期 / 今天 / 未来 / 无截止日期分组。

输入的待办已在 SQL 层按 ``deadline_iso`` 排序，组内保持该顺序；
分组只影响展示，不改变状态变更需人工确认的流程。

注意：分组字典使用 ``rows`` 而非 ``items`` 作为列表键，避免在 Jinja
模板中与 dict 内置的 ``items()`` 方法冲突。
"""
from __future__ import annotations

from datetime import datetime

from web.timefmt import parse_iso


def group_todos(todos) -> list[dict]:
    groups = [
        {"key": "overdue", "title": "已逾期", "rows": []},
        {"key": "today", "title": "今天到期", "rows": []},
        {"key": "upcoming", "title": "未来计划", "rows": []},
        {"key": "nodate", "title": "无截止日期", "rows": []},
    ]
    index = {g["key"]: g["rows"] for g in groups}
    now = datetime.now()
    today = now.date()

    for t in todos:
        parsed = parse_iso(t["deadline_iso"])
        if not parsed:
            index["nodate"].append(t)
            continue
        dtobj, _ = parsed
        diff = (dtobj.date() - today).days
        if diff < 0 or (diff == 0 and dtobj < now):
            index["overdue"].append(t)
        elif diff == 0:
            index["today"].append(t)
        else:
            index["upcoming"].append(t)

    return [g for g in groups if g["rows"]]
