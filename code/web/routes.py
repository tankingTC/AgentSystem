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

# 注册中文标签与时间友好化过滤器（英文枚举仍用于 badge 的 class 与逻辑）
from web import labels, timefmt  # noqa: E402
templates.env.filters.update({
    "zh_intent": labels.zh_intent,
    "zh_email": labels.zh_email,
    "zh_todo": labels.zh_todo,
    "zh_confirm": labels.zh_confirm,
    "zh_draft": labels.zh_draft,
    "zh_mem": labels.zh_mem,
    "zh_remind": labels.zh_remind,
    "zh_kind": labels.zh_kind,
    "zh_source": labels.zh_source,
    "dt": timefmt.friendly,
    "rel": timefmt.relative,
})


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


INTENT_VALUES = ("notice", "todo", "meeting", "general")
EMAIL_STATUS_VALUES = ("received", "processing", "waiting_confirm",
                       "processed", "done")


@router.get("/")
def page_emails(request: Request, q: str = "", intent: str = "",
                status: str = "", account: str = ""):
    from web.mail_board import build_sections
    filters = {"q": q, "intent": intent, "status": status, "account": account}
    sections, total = build_sections(filters)
    with get_conn() as conn:
        accounts = conn.execute(
            "SELECT id,label,provider,email_addr FROM mail_accounts ORDER BY id"
        ).fetchall()
    active_filter = bool((q or "").strip() or intent or status or account)
    return templates.TemplateResponse(
        request=request, name="emails.html",
        context={"sections": sections, "total": total, "accounts": accounts,
                 "active": "emails",
                 "filters": {"q": (q or "").strip(), "intent": intent,
                             "status": status, "account": account,
                             "active": active_filter}},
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
    from web.todo_view import group_todos
    with get_conn() as conn:
        todos = conn.execute(
            """SELECT t.*, e.subject FROM todos t
               LEFT JOIN emails e ON e.id=t.email_id
               WHERE t.source='agent' ORDER BY t.deadline_iso"""
        ).fetchall()
    groups = group_todos(todos)
    return templates.TemplateResponse(
        request=request, name="todos.html",
        context={"todos": todos, "groups": groups, "active": "todos"}
    )


@router.get("/calendar")
def page_calendar(request: Request, view: str = "month", date: str = ""):
    from web.calendar_util import parse_anchor, calendar_model
    with get_conn() as conn:
        events = conn.execute(
            "SELECT * FROM calendar_events ORDER BY start_time"
        ).fetchall()
    anchor = parse_anchor(date)
    cal = calendar_model(events, view, anchor)
    return templates.TemplateResponse(
        request=request, name="calendar.html",
        context={"cal": cal, "events": events, "active": "calendar"}
    )


@router.get("/confirms")
def page_confirms(request: Request):
    from web.confirm_view import describe_confirm, tool_cn
    with get_conn() as conn:
        pending_rows = conn.execute(
            "SELECT * FROM confirm_requests WHERE status='pending' ORDER BY id"
        ).fetchall()
        history_rows = conn.execute(
            "SELECT * FROM confirm_requests WHERE status!='pending' "
            "ORDER BY id DESC LIMIT 30"
        ).fetchall()
    pending = []
    for r in pending_rows:
        d = dict(r)
        d["_view"] = describe_confirm(r["tool_name"], r["arguments"])
        pending.append(d)
    history = []
    for r in history_rows:
        d = dict(r)
        d["_tool_cn"] = tool_cn(r["tool_name"])
        history.append(d)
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


@router.get("/api/counts")
def api_counts():
    """导航角标数据：待确认、未完成待办、到点提醒数量。"""
    from services.reminder_service import scan_due
    scan_due()  # 先按需扫描，保证到点提醒状态最新
    with get_conn() as conn:
        pending_confirm = conn.execute(
            "SELECT COUNT(*) FROM confirm_requests WHERE status='pending'"
        ).fetchone()[0]
        open_todo = conn.execute(
            "SELECT COUNT(*) FROM todos WHERE source='agent' AND status!='done'"
        ).fetchone()[0]
        due_reminder = conn.execute(
            "SELECT COUNT(*) FROM calendar_events WHERE kind='reminder' "
            "AND remind_status='fired'"
        ).fetchone()[0]
    return {"pending_confirm": pending_confirm,
            "open_todo": open_todo,
            "due_reminder": due_reminder}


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


# ---------- 多邮箱账户管理 ----------

@router.get("/api/mail-providers")
def api_mail_providers():
    """服务商预设：供设置页下拉与自动填充。"""
    from ingestion.providers import provider_list
    return {"providers": provider_list()}


@router.get("/api/mail-accounts")
def api_list_accounts():
    from services.account_service import list_accounts
    return {"accounts": list_accounts()}


@router.post("/api/mail-accounts")
async def api_create_account(request: Request):
    from services.account_service import create_account
    payload = await request.json()
    auth_code = payload.pop("auth_code", "") or ""
    if not auth_code:
        return JSONResponse({"error": "请填写邮箱授权码"}, status_code=400)
    try:
        account_id = create_account(payload, auth_code)
    except (KeyError, ValueError) as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return JSONResponse({"id": account_id}, status_code=201)


@router.put("/api/mail-accounts/{account_id}")
async def api_update_account(account_id: int, request: Request):
    from services.account_service import update_account
    payload = await request.json()
    auth_code = payload.pop("auth_code", None)
    ok = update_account(account_id, payload, auth_code)
    if not ok:
        return JSONResponse({"error": "账户不存在"}, status_code=404)
    return JSONResponse({"id": account_id, "updated": True})


@router.delete("/api/mail-accounts/{account_id}")
def api_delete_account(account_id: int):
    from services.account_service import delete_account
    if not delete_account(account_id):
        return JSONResponse({"error": "账户不存在"}, status_code=404)
    return JSONResponse({"id": account_id, "deleted": True})


@router.post("/api/mail-accounts/sync")
def api_sync_all_accounts():
    """手动同步全部启用账户。"""
    from services.mail_sync_service import sync_all
    return {"results": sync_all()}


@router.post("/api/mail-accounts/{account_id}/sync")
def api_sync_one_account(account_id: int):
    """手动同步单个账户。"""
    from services.mail_sync_service import sync_account
    return sync_account(account_id)


@router.post("/api/mail-accounts/test")
async def api_test_account(request: Request):
    """测试 IMAP 连接：带 account_id 用已存凭据，否则用临时表单数据。"""
    from services import account_service
    payload = await request.json()
    if payload.get("account_id"):
        saved = account_service.get_raw_account(int(payload["account_id"]))
        if saved is None:
            return JSONResponse({"ok": False, "message": "账户不存在"},
                                status_code=404)
        return account_service.test_connection(
            saved["imap_host"], saved["imap_port"], bool(saved["imap_ssl"]),
            saved["email_addr"], saved["auth_code"])
    try:
        return account_service.test_connection(
            payload["imap_host"], int(payload["imap_port"]),
            bool(payload["imap_ssl"]),
            payload["email_addr"], payload["auth_code"])
    except (KeyError, TypeError) as exc:
        return JSONResponse({"ok": False, "message": f"参数不完整：{exc}"},
                            status_code=400)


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


@router.get("/api/emails/{email_id}/process")
async def api_process(email_id: int):
    """SSE 过程流：实时推送该邮件的状态机节点，直到 run_end 或客户端断开。"""
    import asyncio
    from services.event_bus import bus

    channel = str(email_id)
    queue = bus.subscribe(channel)

    async def gen():
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
                    continue
                yield "data: " + json.dumps(event, ensure_ascii=False) + "\n\n"
                if event.get("node") == "__run_end__":
                    break
        finally:
            bus.unsubscribe(channel, queue)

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
    from web.confirm_view import describe_result
    approve = bool(body.get("approve"))
    try:
        data = state_machine.decide(confirm_id, approve)
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"error": str(exc)}, status_code=400)
    data["feedback"] = describe_result(
        data["tool_name"], data["result"], approve)
    return JSONResponse(data)


@router.post("/api/confirms/batch")
def api_batch_decide(body: dict):
    """批量批准/拒绝：逐条调用 decide，保留每条独立确认与执行语义。

    单条失败不中断整批，结果按成功 / 失败分组返回。
    """
    raw_ids = body.get("ids") or []
    approve = bool(body.get("approve"))
    done, failed, items = [], [], []
    for raw in raw_ids:
        try:
            cid = int(raw)
        except (TypeError, ValueError):
            failed.append({"id": raw, "error": "编号无效"})
            continue
        try:
            res = state_machine.decide(cid, approve)
        except (KeyError, ValueError) as exc:
            failed.append({"id": cid, "error": str(exc)})
            continue
        done.append(cid)
        items.append({"confirm_id": cid,
                      "feedback": describe_result(
                          res["tool_name"], res["result"], approve)})
    return JSONResponse(
        {"approve": approve, "done": done, "failed": failed, "items": items,
         "done_count": len(done), "failed_count": len(failed)}
    )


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
