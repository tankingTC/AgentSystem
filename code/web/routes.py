"""工作台路由：页面渲染 + 交互 API（对应论文 5.6）。"""
from __future__ import annotations

import json

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.templating import Jinja2Templates

from agent import state_machine
from db.database import get_conn
from tools import memory

router = APIRouter()
templates = Jinja2Templates(directory="web/templates")


# ---------- 页面 ----------

@router.get("/dashboard")
def page_dashboard(request: Request):
    from tools.metering import cost_summary
    return templates.TemplateResponse(
        request=request, name="dashboard.html",
        context={"s": cost_summary(), "active": "dashboard"})


@router.get("/settings")
def page_settings(request: Request):
    from app_settings import load
    return templates.TemplateResponse(
        request=request, name="settings.html",
        context={"s": load(), "active": "settings"})


@router.get("/")
def page_emails(request: Request):
    with get_conn() as conn:
        emails = conn.execute(
            "SELECT * FROM emails ORDER BY id"
        ).fetchall()
    return templates.TemplateResponse(
        request=request, name="emails.html",
        context={"emails": emails, "active": "emails"}
    )


@router.get("/emails/{email_id}")
def page_email_detail(request: Request, email_id: int):
    with get_conn() as conn:
        mail = conn.execute(
            "SELECT * FROM emails WHERE id=?", [email_id]
        ).fetchone()
        todos = conn.execute(
            "SELECT * FROM todos WHERE email_id=? AND source='agent'",
            [email_id],
        ).fetchall()
        gold_todos = conn.execute(
            "SELECT * FROM todos WHERE email_id=? AND source='gold'",
            [email_id],
        ).fetchall()
        confirms = conn.execute(
            "SELECT * FROM confirm_requests WHERE email_id=? ORDER BY id",
            [email_id],
        ).fetchall()
        drafts = conn.execute(
            "SELECT * FROM reply_drafts WHERE email_id=?", [email_id]
        ).fetchall()
        own_memories = conn.execute(
            """SELECT id, mem_type, chunk_text, weight
               FROM memory_chunks WHERE email_id=? ORDER BY id""",
            [email_id],
        ).fetchall()
    return templates.TemplateResponse(
        request=request, name="email_detail.html",
        context={"mail": mail, "todos": todos, "gold_todos": gold_todos,
                 "confirms": confirms, "drafts": drafts,
                 "own_memories": own_memories, "active": "emails"},
    )


@router.get("/todos")
def page_todos(request: Request):
    with get_conn() as conn:
        todos = conn.execute(
            """SELECT t.*, e.subject FROM todos t
               LEFT JOIN emails e ON e.id=t.email_id
               WHERE t.source='agent' ORDER BY t.deadline_iso"""
        ).fetchall()
    return templates.TemplateResponse(
        request=request, name="todos.html",
        context={"todos": todos, "active": "todos"}
    )


@router.get("/calendar")
def page_calendar(request: Request):
    with get_conn() as conn:
        events = conn.execute(
            "SELECT * FROM calendar_events ORDER BY start_time"
        ).fetchall()
    return templates.TemplateResponse(
        request=request, name="calendar.html",
        context={"events": events, "active": "calendar"}
    )


@router.get("/confirms")
def page_confirms(request: Request):
    with get_conn() as conn:
        pending = conn.execute(
            "SELECT * FROM confirm_requests WHERE status='pending' ORDER BY id"
        ).fetchall()
        history = conn.execute(
            "SELECT * FROM confirm_requests WHERE status!='pending' ORDER BY id DESC LIMIT 30"
        ).fetchall()
    return templates.TemplateResponse(
        request=request, name="confirms.html",
        context={"pending": pending, "history": history,
                 "active": "confirms"}
    )


@router.get("/logs")
def page_logs(request: Request):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM agent_logs ORDER BY id DESC LIMIT 200"
        ).fetchall()
    from app_settings import get as get_setting
    from security.masking import mask_text
    do_mask = get_setting("enable_masking")
    logs = []
    for r in rows:
        d = dict(r)
        if do_mask and d.get("result"):
            d["result"] = mask_text(d["result"])
        logs.append(d)
    return templates.TemplateResponse(
        request=request, name="logs.html",
        context={"logs": logs, "active": "logs"}
    )


@router.get("/reminders")
def page_reminders(request: Request):
    from services.reminder_service import get_overview
    return templates.TemplateResponse(
        request=request, name="reminders.html",
        context={"data": get_overview(), "active": "reminders"})


# ---------- API ----------

@router.get("/api/health")
def health():
    from config import MODE, use_llm
    return {"status": "ok", "mode": MODE, "llm_enabled": use_llm()}


@router.get("/api/remote-models")
def api_remote_models():
    try:
        from intelligence.llm_client import list_remote_models
        return {"models": list_remote_models()}
    except Exception as exc:  # noqa: BLE001
        return {"models": [], "error": str(exc)}


@router.post("/api/settings")
async def api_save_settings(request: Request):
    payload = await request.json()
    from app_settings import save
    return save(payload)


@router.post("/api/emails/{email_id}/smart-reply")
def api_smart_reply(email_id: int):
    try:
        from services.reply_service import smart_reply
        return JSONResponse(smart_reply(email_id))
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"error": str(exc)}, status_code=500)


@router.get("/api/memory/search")
def api_memory_search(q: str = "", email_id: int | None = None, top_k: int = 5):
    """记忆混合检索（只读）：返回带评分明细的召回片段。"""
    query = (q or "").strip()
    if not query and email_id is not None:
        with get_conn() as conn:
            row = conn.execute(
                "SELECT subject, summary FROM emails WHERE id=?", [email_id]
            ).fetchone()
        if row:
            query = f"{row['subject'] or ''} {row['summary'] or ''}".strip()
    if not query:
        return {"query": "", "results": []}
    try:
        return {"query": query,
                "results": memory.recall_scored(query, top_k=top_k)}
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"error": str(exc)}, status_code=500)


@router.get("/api/emails/{email_id}")
def api_email_json(email_id: int):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM emails WHERE id=?", [email_id]).fetchone()
    if row is None:
        return JSONResponse({"error": "邮件不存在"}, status_code=404)
    return JSONResponse(dict(row))


@router.get("/api/emails/{email_id}/stream")
def api_stream(email_id: int):
    """SSE 流式摘要：在线走 chat_stream，离线逐字输出摘要。"""
    import asyncio
    from agent.state_machine import load_email
    from config import use_llm

    email = load_email(email_id)

    async def gen():
        if use_llm():
            from intelligence.llm_client import chat_stream
            from intelligence.prompts import SUMMARIZE_SYS
            for piece in chat_stream(
                    [{"role": "system", "content": SUMMARIZE_SYS},
                     {"role": "user", "content": email.clean_text}]):
                yield f"data: {piece}\n\n"
        else:
            from intelligence import offline_engine
            text = offline_engine.summarize(email.body)
            for ch in text:
                yield f"data: {ch}\n\n"
                await asyncio.sleep(0.01)
        yield "data: [DONE]\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")


@router.post("/api/emails/{email_id}/run")
def api_run(email_id: int):
    try:
        result = state_machine.run(email_id)
        memory.build_memory(email_id)
        return JSONResponse(result)
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"error": str(exc)}, status_code=500)


@router.post("/api/confirms/{confirm_id}/decide")
def api_decide(confirm_id: int, body: dict):
    approve = bool(body.get("approve"))
    try:
        return JSONResponse(
            state_machine.decide(confirm_id, approve)
        )
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"error": str(exc)}, status_code=400)


@router.post("/api/todos/{todo_id}/status")
def api_todo_status(todo_id: int, body: dict):
    # 状态变更同样是写操作：先建确认请求，由用户在确认中心批准
    new_status = body.get("status")
    with get_conn() as conn:
        row = conn.execute(
            "SELECT email_id FROM todos WHERE id=? AND source='agent'",
            [todo_id],
        ).fetchone()
        if row is None:
            return JSONResponse({"error": "待办不存在"}, status_code=404)
        arguments = json.dumps({"task_id": todo_id, "status": new_status},
                               ensure_ascii=False)
        cur = conn.execute(
            """INSERT INTO confirm_requests (email_id, tool_name, arguments, status)
               VALUES (?, 'update_task_status', ?, 'pending')""",
            [row["email_id"], arguments],
        )
        conn.commit()
    return JSONResponse({"confirm_id": cur.lastrowid,
                         "message": "已生成确认请求，请在确认中心批准"})


@router.post("/api/reminders/check")
def api_reminders_check():
    """手动触发到点扫描，返回本次新触发的提醒。"""
    from services.reminder_service import scan_due
    fired = scan_due()
    return JSONResponse({"fired": len(fired), "items": fired})


@router.post("/api/reminders/{reminder_id}/done")
def api_reminder_done(reminder_id: int):
    from services.reminder_service import mark_done
    changed = mark_done(reminder_id)
    if not changed:
        return JSONResponse({"error": "提醒不存在"}, status_code=404)
    return JSONResponse({"reminder_id": reminder_id,
                         "remind_status": "done"})
