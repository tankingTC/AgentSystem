"""建库并导入测试邮件集：python -m scripts.init_db [--reset]"""
from __future__ import annotations

import sys

from db.database import get_conn, init_schema
from ingestion.mock_adapter import MockMailAdapter
from ingestion.parser import parse_and_store


def main(reset: bool = False) -> None:
    if reset:
        from config import DB_PATH
        if DB_PATH.exists():
            DB_PATH.unlink()
            print(f"已删除旧数据库: {DB_PATH}")

    init_schema()
    adapter = MockMailAdapter()
    emails = adapter.fetch_all()
    gold_map = adapter.fetch_gold()

    for email in emails:
        parse_and_store(email, gold_map.get(email.id))

    with get_conn() as conn:
        n_mail = conn.execute("SELECT COUNT(*) FROM emails").fetchone()[0]
        n_gold_todo = conn.execute(
            "SELECT COUNT(*) FROM todos WHERE source='gold'"
        ).fetchone()[0]

    print(f"初始化完成：{n_mail} 封邮件，{n_gold_todo} 条金标准待办")


if __name__ == "__main__":
    main(reset="--reset" in sys.argv)
