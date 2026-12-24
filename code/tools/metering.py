"""Token 与成本计量（对应优化方案 D、G）。

按模型单价统计输入/输出 token、单次成本与延迟，写入 cost_records；
离线模式 token 为 0，仅记录延迟。单价为可配置的近似值，实验以实际
厂商报价为准并在论文中标注日期。
"""
from __future__ import annotations

from db.database import get_conn

# 每百万 token 单价（人民币，输入/输出），可按厂商最新报价调整
PRICE_PER_MTOK = {
    "deepseek-chat": (2.0, 8.0),
    "deepseek-reasoner": (4.0, 16.0),
    "qwen-plus": (0.8, 2.0),
    "qwen-turbo": (0.3, 0.6),
    "qwen-max": (20.0, 60.0),
    "glm-4-plus": (50.0, 50.0),
    "glm-4-flash": (0.0, 0.0),
    "glm-4-air": (1.0, 1.0),
    # 阿里云 MaaS 新模型，以下为 flash 级近似值，请以阿里云实际报价为准
    "deepseek-v4.1-flash": (0.5, 1.5),
}


def estimate_cost(model: str, prompt_tokens: int,
                  completion_tokens: int) -> float:
    pin, pout = PRICE_PER_MTOK.get(model, (0.0, 0.0))
    return round(prompt_tokens / 1e6 * pin +
                 completion_tokens / 1e6 * pout, 6)


def record_usage(model: str, prompt_tokens: int, completion_tokens: int,
                 latency: float, email_id: int | None = None) -> float:
    cost = estimate_cost(model, prompt_tokens, completion_tokens)
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO cost_records
               (email_id, model, prompt_tokens, completion_tokens, cost, latency)
               VALUES (?, ?, ?, ?, ?, ?)""",
            [email_id, model, prompt_tokens, completion_tokens, cost, latency])
        conn.commit()
    return cost


def cost_summary() -> dict:
    with get_conn() as conn:
        agg = conn.execute(
            """SELECT COUNT(*) n,
               COALESCE(SUM(prompt_tokens),0) pt,
               COALESCE(SUM(completion_tokens),0) ct,
               COALESCE(SUM(cost),0) cost,
               COALESCE(AVG(latency),0) avg_latency
               FROM cost_records""").fetchone()
        by_model = conn.execute(
            """SELECT model, COUNT(*) n, SUM(cost) cost
               FROM cost_records GROUP BY model""").fetchall()
        mails = conn.execute(
            """SELECT status, COUNT(*) n FROM emails GROUP BY status""").fetchall()
        intent = conn.execute(
            """SELECT intent, COUNT(*) n FROM emails
               WHERE intent IS NOT NULL GROUP BY intent""").fetchall()
        tool_dist = conn.execute(
            """SELECT action, COUNT(*) n FROM agent_logs
               WHERE node='tool_call' GROUP BY action""").fetchall()
        success = conn.execute(
            """SELECT SUM(success) ok, COUNT(*) total FROM agent_logs
               WHERE node='tool_call'""").fetchone()
    return {
        "calls": agg["n"], "prompt_tokens": agg["pt"],
        "completion_tokens": agg["ct"], "total_cost": round(agg["cost"], 6),
        "avg_latency": round(agg["avg_latency"], 4),
        "by_model": [dict(r) for r in by_model],
        "mail_status": [dict(r) for r in mails],
        "intent_dist": [dict(r) for r in intent],
        "tool_dist": [dict(r) for r in tool_dist],
        "tool_success_rate": round(success["ok"] / success["total"], 4)
        if success["total"] else 0.0,
    }
