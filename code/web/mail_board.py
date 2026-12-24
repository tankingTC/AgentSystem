# -*- coding: utf-8 -*-
"""首页邮件板块视图：按邮箱账户/服务商动态分组，板块随配置生成。

- 每个已配置账户对应一个板块（含服务商、邮箱、数量、同步信息）
- account_id=0 的本地 Mock 邮件归入"本地演示数据"板块
- 筛选（关键词/意图/状态/账户）在 SQL 层完成，再按账户分组
"""
from __future__ import annotations

from db.database import get_conn
from ingestion import providers

INTENT_VALUES = ("notice", "todo", "meeting", "general")
EMAIL_STATUS_VALUES = ("received", "processing", "waiting_confirm",
                       "processed", "done")


def _build_where(filters: dict) -> tuple[str, list]:
    clauses: list[str] = []
    params: list = []
    keyword = (filters.get("q") or "").strip()
    if keyword:
        clauses.append("(subject LIKE ? OR sender LIKE ? OR body LIKE ?)")
        like = f"%{keyword}%"
        params.extend([like, like, like])
    if filters.get("intent") in INTENT_VALUES:
        clauses.append("intent = ?")
        params.append(filters["intent"])
    if filters.get("status") in EMAIL_STATUS_VALUES:
        clauses.append("status = ?")
        params.append(filters["status"])
    if filters.get("account"):
        clauses.append("account_id = ?")
        params.append(int(filters["account"]))
    return ((" WHERE " + " AND ".join(clauses)) if clauses else ""), params


def build_sections(filters: dict) -> tuple[list[dict], int]:
    """返回 (板块列表, 筛选后邮件总数)。"""
    where, params = _build_where(filters)
    with get_conn() as conn:
        mails = conn.execute(
            f"SELECT * FROM emails{where} ORDER BY account_id, id",
            params).fetchall()
        accounts = conn.execute(
            "SELECT * FROM mail_accounts ORDER BY id").fetchall()

    grouped: dict[int, list] = {}
    for m in mails:
        grouped.setdefault(m["account_id"], []).append(m)

    sections: list[dict] = []
    # 真实账户板块（配置即生成，即使当前筛选下无邮件也保留）
    for acc in accounts:
        preset = providers.get_preset(acc["provider"])
        sections.append({
            "account_id": acc["id"],
            "is_demo": False,
            "provider": acc["provider"],
            "provider_label": preset["label"],
            "title": acc["label"] or preset["label"],
            "email_addr": acc["email_addr"],
            "enabled": bool(acc["enabled"]),
            "last_sync_at": acc["last_sync_at"],
            "rows": grouped.get(acc["id"], []),
        })
    # 本地演示板块
    demo_rows = grouped.get(0, [])
    if demo_rows or not accounts:
        sections.append({
            "account_id": 0, "is_demo": True,
            "provider": "demo", "provider_label": "本地演示",
            "title": "本地演示数据", "email_addr": "Mock 收件箱",
            "enabled": True, "last_sync_at": None, "rows": demo_rows,
        })

    for sec in sections:
        sec["count"] = len(sec["rows"])
    return sections, len(mails)
