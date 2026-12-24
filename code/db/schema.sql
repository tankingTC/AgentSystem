-- 系统数据库表结构（优化版，对应论文 4.5）

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_meta (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS emails (
    id INTEGER PRIMARY KEY,
    sender TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    recv_date TEXT NOT NULL,
    intent TEXT,
    summary TEXT,
    gold_intent TEXT,
    status TEXT NOT NULL DEFAULT 'received',
    processed_at TEXT,
    account_id INTEGER NOT NULL DEFAULT 0,   -- 所属邮箱账户，0=本地演示(Mock)
    message_uid TEXT,                       -- IMAP UID，用于增量去重
    folder TEXT NOT NULL DEFAULT 'INBOX'
);

-- 多邮箱账户配置（真实 IMAP/SMTP），与 emails 通过 account_id 关联
CREATE TABLE IF NOT EXISTS mail_accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    label TEXT NOT NULL,                                   -- 备注名
    provider TEXT NOT NULL DEFAULT 'custom',               -- qq/163/126/gmail/outlook/aliyun/custom
    email_addr TEXT NOT NULL,                              -- 邮箱地址
    auth_code TEXT NOT NULL,                               -- 授权码（本地存储，界面脱敏回显）
    imap_host TEXT NOT NULL,
    imap_port INTEGER NOT NULL DEFAULT 993,
    imap_ssl INTEGER NOT NULL DEFAULT 1,
    smtp_host TEXT NOT NULL,
    smtp_port INTEGER NOT NULL DEFAULT 465,
    smtp_ssl INTEGER NOT NULL DEFAULT 1,
    enabled INTEGER NOT NULL DEFAULT 1,
    last_sync_at TEXT,
    created_at TEXT DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS todos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email_id INTEGER NOT NULL,
    task TEXT NOT NULL,
    owner TEXT,
    deadline_raw TEXT,
    deadline_iso TEXT,
    gold_deadline_iso TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    source TEXT NOT NULL DEFAULT 'agent',
    FOREIGN KEY (email_id) REFERENCES emails(id)
);

CREATE TABLE IF NOT EXISTS calendar_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT,
    reminder TEXT,
    kind TEXT NOT NULL DEFAULT 'event',
    remind_status TEXT NOT NULL DEFAULT 'waiting',
    fired_at TEXT,
    email_id INTEGER,
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (email_id) REFERENCES emails(id)
);

CREATE TABLE IF NOT EXISTS confirm_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email_id INTEGER,
    tool_name TEXT NOT NULL,
    arguments TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    decided_at TEXT,
    FOREIGN KEY (email_id) REFERENCES emails(id)
);

CREATE TABLE IF NOT EXISTS agent_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email_id INTEGER,
    ts TEXT DEFAULT (datetime('now', 'localtime')),
    node TEXT NOT NULL,
    action TEXT,
    arguments TEXT,
    result TEXT,
    operator TEXT,
    success INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS memory_chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email_id INTEGER NOT NULL,
    chunk_text TEXT NOT NULL,
    embedding TEXT,
    mem_type TEXT NOT NULL DEFAULT 'episodic',  -- working/episodic/longterm
    weight REAL NOT NULL DEFAULT 1.0,
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (email_id) REFERENCES emails(id)
);

CREATE TABLE IF NOT EXISTS reply_drafts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email_id INTEGER NOT NULL,
    content TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft',
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (email_id) REFERENCES emails(id)
);

CREATE TABLE IF NOT EXISTS cost_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email_id INTEGER,
    model TEXT,
    prompt_tokens INTEGER DEFAULT 0,
    completion_tokens INTEGER DEFAULT 0,
    cost REAL DEFAULT 0,
    latency REAL,
    ts TEXT DEFAULT (datetime('now', 'localtime'))
);

-- 索引（优化高频查询）
CREATE INDEX IF NOT EXISTS idx_emails_intent ON emails(intent);
CREATE INDEX IF NOT EXISTS idx_todos_email ON todos(email_id);
CREATE INDEX IF NOT EXISTS idx_todos_status ON todos(status);
CREATE INDEX IF NOT EXISTS idx_logs_email ON agent_logs(email_id);
CREATE INDEX IF NOT EXISTS idx_events_start ON calendar_events(start_time);
CREATE INDEX IF NOT EXISTS idx_memory_type ON memory_chunks(mem_type);
-- 账户相关索引统一在迁移 v3 中创建（旧库需先 ALTER 加列，避免 executescript 引用缺失列）
