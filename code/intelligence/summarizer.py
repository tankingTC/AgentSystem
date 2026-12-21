"""摘要生成统一入口。"""
from __future__ import annotations

from ingestion.models import Email
from intelligence import offline_engine


def summarize(email: Email) -> str:
    from config import use_llm
    if use_llm():
        from intelligence.llm_client import llm_summarize
        return llm_summarize(email)
    return offline_engine.summarize(email.body)
