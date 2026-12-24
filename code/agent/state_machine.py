"""ReAct 智能体状态机（优化版）：Plan → Act → Observe → Reflect 多轮循环。

能力：子任务分解、置信度路由、写操作人工确认、工具失败自我纠错、
结构化日志与崩溃恢复。状态全部落库，支持跨请求恢复与审计回放。
"""
from __future__ import annotations

import json
from datetime import datetime

from config import MAX_AGENT_STEPS, MAX_RETRIES, use_llm
from db.database import get_conn, log
from ingestion.models import Email
from tools import registry
from tools.base import ToolValidationError


# ---------- 数据加载 ----------

def load_email(email_id: int) -> Email:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM emails WHERE id=?", [email_id]).fetchone()
    if row is None:
        raise KeyError(f"邮件不存在: {email_id}")
    return Email(id=row["id"], sender=row["sender"], subject=row["subject"],
                 body=row["body"], recv_date=row["recv_date"])


def _set_status(email_id: int, status: str) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE emails SET status=? WHERE id=?", [status, email_id])
        conn.commit()


# ---------- 离线规划 ----------

def _offline_plan(email: Email, todo_items: list) -> list[dict]:
    from intelligence import offline_engine
    intent = offline_engine.classify_intent(email.clean_text)
    actions: list[dict] = []
    if intent == "meeting":
        for item in todo_items:
            actions.append({
                "tool": "create_calendar_event",
                "arguments": {"title": email.subject,
                              "start_time": item.deadline_iso or email.recv_date,
                              "email_id": email.id},
            })
    elif intent == "todo":
        for item in todo_items:
            actions.append({
                "tool": "create_task",
                "arguments": {"task": item.task, "deadline_raw": item.deadline_raw,
                              "deadline_iso": item.deadline_iso,
                              "email_id": email.id},
            })
    if actions:
        actions.append({
            "tool": "draft_reply",
            "arguments": {"email_id": email.id,
                          "content": f"您好，邮件已收到，我会按要求处理并及时反馈。（{email.subject}）"},
        })
    return actions


def _plan(email: Email, todo_items: list) -> list[dict]:
    if use_llm():
        from intelligence.llm_client import llm_plan_actions
        return llm_plan_actions(email, todo_items, registry.describe())
    return _offline_plan(email, todo_items)


# ---------- 反思节点 ----------

def _reflect(email_id: int, goal: str, observations: list,
             expected: int) -> tuple[bool, str]:
    if use_llm():
        try:
            from intelligence.llm_client import llm_reflect
            met, assessment = llm_reflect(goal, observations)
            log(email_id, "reflection", result=assessment, success=True)
            return met, assessment
        except Exception:  # 降级规则反思
            pass
    ok_n = sum(1 for o in observations if o.get("success"))
    met = ok_n >= expected and expected > 0
    assessment = f"规则反思：成功 {ok_n}/{expected}，目标{'达成' if met else '未达成'}"
    log(email_id, "reflection", result=assessment, success=met)
    return met, assessment


# ---------- 自我纠错的工具执行 ----------

def _repair_arguments(tool_name: str, arguments: dict, email: Email) -> dict:
    repaired = dict(arguments)
    if tool_name == "create_calendar_event":
        repaired.setdefault("title", email.subject)
        repaired.setdefault("start_time", email.recv_date)
    if tool_name == "create_task":
        repaired.setdefault("task", email.subject)
    return repaired


def _invoke(email_id: int, tool_name: str, arguments: dict,
            email: Email) -> dict:
    for attempt in range(MAX_RETRIES + 1):
        try:
            result = registry.invoke(tool_name, arguments)
            log(email_id, "tool_call", action=tool_name,
                arguments=arguments, result=result, success=True)
            return result
        except (ToolValidationError, KeyError, ValueError) as exc:
            log(email_id, "tool_error", action=tool_name,
                arguments=arguments, result=str(exc), success=False)
            # 自我纠错：LLM 带错误重问；离线做规则修复
            if use_llm():
                arguments = _llm_fix(tool_name, arguments, str(exc))
            else:
                arguments = _repair_arguments(tool_name, arguments, email)
    raise RuntimeError(f"工具 {tool_name} 纠错后仍失败")


def _llm_fix(tool_name: str, arguments: dict, error: str) -> dict:
    from intelligence.llm_client import llm_fix_arguments
    return llm_fix_arguments(tool_name, arguments, error)


# ---------- 主处理入口 ----------

def run(email_id: int) -> dict:
    email = load_email(email_id)
    _set_status(email_id, "processing")
    log(email_id, "start", action="receive", result=email.subject)

    # 提示注入检测（可在设置中开关）：命中则隔离标注，不把正文当作指令
    from app_settings import get as get_setting
    if get_setting("enable_injection_guard"):
        from security.injection import detect_injection
        injection = detect_injection(email.body)
        if injection["is_malicious"]:
            log(email_id, "injection_blocked", result=injection["hits"],
                success=False)

    from intelligence.classifier import classify_intent
    from intelligence.summarizer import summarize
    from intelligence.extractor import extract_todos
    from app_settings import get as get_setting

    intent, confidence = classify_intent(email)

    # 置信度路由：低置信且可用 LLM 时复核（阈值可在设置中调整）
    threshold = get_setting("confidence_threshold")
    if confidence and confidence < threshold and use_llm():
        log(email_id, "confidence_routing", result=f"低置信 {confidence}，转复核")
        intent, confidence = classify_intent(email)

    summary = summarize(email)
    todo_items = extract_todos(email)
    log(email_id, "intelligence", action="classify",
        result={"intent": intent, "confidence": confidence,
                "n_todos": len(todo_items)})

    with get_conn() as conn:
        conn.execute(
            """UPDATE emails SET intent=?, summary=?, status='processing',
               processed_at=datetime('now','localtime') WHERE id=?""",
            [intent, summary, email_id])
        conn.commit()

    actions = _plan(email, todo_items)
    log(email_id, "plan", result={"n_actions": len(actions)})

    n_confirm = 0
    observations: list[dict] = []
    expected_reads = 0
    for action in actions[:MAX_AGENT_STEPS]:
        tool_name, arguments = action["tool"], action["arguments"]
        if registry.is_write(tool_name):
            with get_conn() as conn:
                cur = conn.execute(
                    """INSERT INTO confirm_requests
                       (email_id, tool_name, arguments, status)
                       VALUES (?, ?, ?, 'pending')""",
                    [email_id, tool_name,
                     json.dumps(arguments, ensure_ascii=False)])
                conn.commit()
            n_confirm += 1
            log(email_id, "human_confirm", action=tool_name,
                arguments=arguments, result=f"confirm_id={cur.lastrowid}")
        else:
            expected_reads += 1
            result = _invoke(email_id, tool_name, arguments, email)
            observations.append({"tool": tool_name, "success": True,
                                 "result": result})
            _reflect(email_id, f"完成 {email.subject}", observations,
                     expected_reads)

    final_status = "waiting_confirm" if n_confirm else "done"
    if final_status == "done":
        log(email_id, "finish", action="done")
    _set_status(email_id, final_status)

    # 显式结束事件（不入库）：通知 SSE 过程流关闭，覆盖 done 与 waiting_confirm
    from services.event_bus import bus
    bus.publish(str(email_id), {
        "node": "__run_end__", "email_id": email_id,
        "status": final_status, "success": True})

    return {"email_id": email_id, "intent": intent,
            "confidence": confidence, "summary": summary,
            "n_actions": len(actions), "n_confirm": n_confirm,
            "status": final_status}


# ---------- 人工确认 ----------

def decide(confirm_id: int, approve: bool, operator: str = "user") -> dict:
    with get_conn() as conn:
        req = conn.execute(
            "SELECT * FROM confirm_requests WHERE id=?", [confirm_id]).fetchone()
        if req is None:
            raise KeyError(f"确认请求不存在: {confirm_id}")
        if req["status"] != "pending":
            raise ValueError("该请求已处理")
        decided_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            "UPDATE confirm_requests SET status=?, decided_at=? WHERE id=?",
            ["approved" if approve else "rejected", decided_at, confirm_id])
        conn.commit()
        email_id = req["email_id"]

    email = load_email(email_id)
    if approve:
        arguments = json.loads(req["arguments"])
        result = _invoke(email_id, req["tool_name"], arguments, email)
    else:
        result = {"status": "rejected"}
        log(email_id, "human_confirm", action=req["tool_name"],
            result="用户拒绝", operator=operator, success=False)

    with get_conn() as conn:
        remaining = conn.execute(
            "SELECT COUNT(*) FROM confirm_requests WHERE email_id=? AND status='pending'",
            [email_id]).fetchone()[0]
        if remaining == 0:
            conn.execute("UPDATE emails SET status='done' WHERE id=?", [email_id])
            conn.commit()
            _reflect(email_id, f"完成 {email.subject}",
                     [{"tool": req["tool_name"], "success": approve}], 1)
            log(email_id, "finish", action="done")
    return {"confirm_id": confirm_id, "tool_name": req["tool_name"],
            "result": result, "remaining": remaining}


# ---------- 崩溃恢复 ----------

def recover_stuck() -> int:
    """把无待确认却停留在 processing 的邮件复位，避免僵尸状态。"""
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT DISTINCT e.id FROM emails e
               WHERE e.status='processing'
               AND NOT EXISTS (SELECT 1 FROM confirm_requests c
                   WHERE c.email_id=e.id AND c.status='pending')""").fetchall()
        for r in rows:
            conn.execute("UPDATE emails SET status='received' WHERE id=?", [r["id"]])
            log(r["id"], "recover", result="processing 僵尸状态复位")
        conn.commit()
    return len(rows)
