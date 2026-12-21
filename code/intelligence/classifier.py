"""意图分类统一入口：真实 LLM 与离线规则双模式。"""
from __future__ import annotations

from ingestion.models import Email
from intelligence import offline_engine


def classify_intent(email: Email) -> tuple[str, float]:
    """返回 (意图标签, 置信度)。"""
    from config import use_llm
    if use_llm():
        from intelligence.llm_client import llm_classify
        return llm_classify(email)
    return offline_engine.classify_intent(email.clean_text), 0.0
