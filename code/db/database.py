"""SQLite 连接管理与通用数据访问。"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Iterable

from config import DB_PATH

SCHEMA_PATH = Path(__file__).parent / "schema.sql"


class _Connection(sqlite3.Connection):
    """with 退出时提交/回滚并关闭，避免连接泄漏。"""

    def __exit__(self, exc_type, exc, tb) -> None:
        if exc_type is None:
            self.commit()
        else:
            self.rollback()
        self.close()


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, factory=_Connection)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_schema() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_conn() as conn:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    # 增量迁移（旧库升级，新库补版本记录）
    from db.migrate import ensure_migrated
    ensure_migrated()


def insert(conn: sqlite3.Connection, table: str, data: dict[str, Any]) -> int:
    cols = ", ".join(data.keys())
    placeholders = ", ".join(["?"] * len(data))
    cur = conn.execute(
        f"INSERT INTO {table} ({cols}) VALUES ({placeholders})",
        list(data.values()),
    )
    return int(cur.lastrowid)


def query_all(sql: str, params: Iterable[Any] = ()) -> list[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute(sql, list(params)).fetchall()


def query_one(sql: str, params: Iterable[Any] = ()) -> sqlite3.Row | None:
    with get_conn() as conn:
        return conn.execute(sql, list(params)).fetchone()


def execute(sql: str, params: Iterable[Any] = ()) -> None:
    with get_conn() as conn:
        conn.execute(sql, list(params))
        conn.commit()


def log(
    email_id: int | None,
    node: str,
    action: str | None = None,
    arguments: Any = None,
    result: Any = None,
    operator: str | None = None,
    success: bool = True,
) -> None:
    """写入智能体执行日志（对应 agent_logs 表）。"""
    def _dump(v: Any) -> str | None:
        if v is None:
            return None
        if isinstance(v, str):
            return v
        return json.dumps(v, ensure_ascii=False)

    with get_conn() as conn:
        conn.execute(
            """INSERT INTO agent_logs
               (email_id, node, action, arguments, result, operator, success)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            [email_id, node, action, _dump(arguments), _dump(result),
             operator, 1 if success else 0],
        )
        conn.commit()
