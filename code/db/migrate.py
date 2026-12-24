"""数据库迁移机制：按版本增量升级，旧库无需重建。

全新库由 schema.sql 直接到最新版本；已有库通过 MIGRATIONS 顺序执行 ALTER。
"""
from __future__ import annotations

from db.database import get_conn
from db.schema_latest import LATEST_VERSION  # 与 schema.sql 保持一致

# 每个迁移：(版本, 可执行 SQL 列表)
MIGRATIONS = {
    1: [
        "CREATE TABLE IF NOT EXISTS schema_meta (key TEXT PRIMARY KEY, value TEXT)",
        "ALTER TABLE memory_chunks ADD COLUMN mem_type TEXT NOT NULL DEFAULT 'episodic'",
        "ALTER TABLE memory_chunks ADD COLUMN weight REAL NOT NULL DEFAULT 1.0",
        """CREATE TABLE IF NOT EXISTS cost_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT, email_id INTEGER, model TEXT,
            prompt_tokens INTEGER DEFAULT 0, completion_tokens INTEGER DEFAULT 0,
            cost REAL DEFAULT 0, latency REAL,
            ts TEXT DEFAULT (datetime('now','localtime')))""",
        "CREATE INDEX IF NOT EXISTS idx_emails_intent ON emails(intent)",
        "CREATE INDEX IF NOT EXISTS idx_todos_email ON todos(email_id)",
        "CREATE INDEX IF NOT EXISTS idx_todos_status ON todos(status)",
        "CREATE INDEX IF NOT EXISTS idx_logs_email ON agent_logs(email_id)",
        "CREATE INDEX IF NOT EXISTS idx_events_start ON calendar_events(start_time)",
        "CREATE INDEX IF NOT EXISTS idx_memory_type ON memory_chunks(mem_type)",
    ],
    2: [
        "ALTER TABLE calendar_events ADD COLUMN kind TEXT NOT NULL DEFAULT 'event'",
        "ALTER TABLE calendar_events ADD COLUMN remind_status TEXT NOT NULL DEFAULT 'waiting'",
        "ALTER TABLE calendar_events ADD COLUMN fired_at TEXT",
        "CREATE INDEX IF NOT EXISTS idx_events_remind ON calendar_events(reminder)",
    ],
    3: [
        """CREATE TABLE IF NOT EXISTS mail_accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            label TEXT NOT NULL,
            provider TEXT NOT NULL DEFAULT 'custom',
            email_addr TEXT NOT NULL,
            auth_code TEXT NOT NULL,
            imap_host TEXT NOT NULL,
            imap_port INTEGER NOT NULL DEFAULT 993,
            imap_ssl INTEGER NOT NULL DEFAULT 1,
            smtp_host TEXT NOT NULL,
            smtp_port INTEGER NOT NULL DEFAULT 465,
            smtp_ssl INTEGER NOT NULL DEFAULT 1,
            enabled INTEGER NOT NULL DEFAULT 1,
            last_sync_at TEXT,
            created_at TEXT DEFAULT (datetime('now', 'localtime')))""",
        "ALTER TABLE emails ADD COLUMN account_id INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE emails ADD COLUMN message_uid TEXT",
        "ALTER TABLE emails ADD COLUMN folder TEXT NOT NULL DEFAULT 'INBOX'",
        "CREATE INDEX IF NOT EXISTS idx_emails_account ON emails(account_id)",
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_emails_account_uid ON emails(account_id, message_uid)",
        "CREATE INDEX IF NOT EXISTS idx_accounts_enabled ON mail_accounts(enabled)",
    ],
}


def _get_version(conn) -> int:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_meta (key TEXT PRIMARY KEY, value TEXT)")
    row = conn.execute(
        "SELECT value FROM schema_meta WHERE key='version'").fetchone()
    return int(row["value"]) if row else 0


def ensure_migrated() -> int:
    with get_conn() as conn:
        current = _get_version(conn)
        for version in sorted(MIGRATIONS):
            if version <= current:
                continue
            for stmt in MIGRATIONS[version]:
                try:
                    conn.execute(stmt)
                except Exception:  # 列已存在等幂等场景忽略
                    pass
            conn.execute(
                "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('version', ?)",
                [str(version)])
        conn.commit()
        return _get_version(conn)
