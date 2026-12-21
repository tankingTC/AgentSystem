"""待办与时间信息抽取统一入口（对应论文 5.3）。"""
from __future__ import annotations

from ingestion.models import Email, TodoItem
from intelligence import offline_engine


def extract_todos(email: Email) -> list[TodoItem]:
    from config import use_llm
    if use_llm():
        from intelligence.llm_client import llm_extract
        return llm_extract(email)
    return offline_engine.extract_todos(email)
