"""全局配置：路径、运行模式、国内模型厂商预设。

所有敏感信息（API 地址、密钥）从环境变量或 code/.env 读取，不硬编码。
"""
from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except Exception:  # 无 python-dotenv 时降级，直接读系统环境变量
    pass

# ---- 路径 ----
CODE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = CODE_DIR.parent
DATA_DIR = PROJECT_DIR / "data"
# 允许通过环境变量指定数据库（测试隔离用），默认使用开发库
DB_PATH = Path(os.getenv("APP_DB_PATH", str(CODE_DIR / "db" / "app.db")))
DATA_JSON = DATA_DIR / "test_emails.json"

# ---- 运行模式 ----
# auto: 有可用密钥则用真实 LLM，否则离线；llm: 强制真实；offline: 强制离线
MODE = os.getenv("APP_MODE", "auto").lower()

# ---- LLM 连接（环境变量覆盖） ----
API_BASE_URL = os.getenv("API_BASE_URL", "").rstrip("/")
API_KEY = os.getenv("API_KEY", "")
MODEL_NAME = os.getenv("MODEL_NAME", "")
HTTP_TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "60"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "2"))

# ---- 国内主流模型厂商预设（OpenAI 兼容协议） ----
PRESET_PROVIDERS = [
    {
        "name": "deepseek",
        "label": "DeepSeek 深度求索",
        "base_url": "https://api.deepseek.com/v1",
        "chat_models": ["deepseek-chat", "deepseek-reasoner"],
        "embedding_models": [],
    },
    {
        "name": "qwen",
        "label": "通义千问（阿里云百炼）",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "chat_models": ["qwen-plus", "qwen-turbo", "qwen-max"],
        "embedding_models": ["text-embedding-v3", "text-embedding-v2"],
    },
    {
        "name": "zhipu",
        "label": "智谱 GLM",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "chat_models": ["glm-4-plus", "glm-4-flash", "glm-4-air"],
        "embedding_models": ["embedding-3"],
    },
]

# ---- Agent 参数 ----
MAX_AGENT_STEPS = int(os.getenv("MAX_AGENT_STEPS", "6"))

# ---- 邮件通道：mock（本地 JSON，默认）或 imap（真实 IMAP/SMTP）----
MAIL_SOURCE = os.getenv("MAIL_SOURCE", "mock").lower()
IMAP_HOST = os.getenv("IMAP_HOST", "")
IMAP_PORT = int(os.getenv("IMAP_PORT", "993"))
IMAP_USER = os.getenv("IMAP_USER", "")
IMAP_AUTH_CODE = os.getenv("IMAP_AUTH_CODE", "")
IMAP_SSL = os.getenv("IMAP_SSL", "1").lower() not in ("0", "false")
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "465"))
SMTP_USER = os.getenv("SMTP_USER", IMAP_USER)
SMTP_AUTH_CODE = os.getenv("SMTP_AUTH_CODE", IMAP_AUTH_CODE)
SMTP_SSL = os.getenv("SMTP_SSL", "1").lower() not in ("0", "false")


def use_llm() -> bool:
    """根据模式与密钥判断是否启用真实大模型；设置页的热更新优先。"""
    try:
        from app_settings import llm_override
        override = llm_override()
        if override is not None:
            return override
    except Exception:
        pass
    if MODE == "offline":
        return False
    if MODE == "llm":
        return True
    return bool(API_KEY and API_BASE_URL)
