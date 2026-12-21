"""智能回复服务（对应论文 5.4）。

完整编排回复生成并产出结构化「流程日志」，让大模型的真实推理过程可见：
start → RAG 上下文检索 → 提示词构建 → 模型调用（原始返回/token/延迟）
→ 输出处理 → 草稿落库。任何外部失败自动降级离线模板并标注。
"""
from __future__ import annotations

import json
import time

from app_settings import load as load_settings
from db.database import get_conn, log
from agent.state_machine import load_email

TONE = {"formal": "正式专业", "concise": "简洁直接", "friendly": "友好亲切"}
LANG = {"zh": "中文", "en": "英文", "auto": "自动跟随邮件语言"}


def _build_system(cfg: dict) -> str:
    rules = [
        "你是专业办公助理，代表邮件收件人撰写回复，只输出回复正文。",
        f"语气风格：{TONE.get(cfg['reply_tone'], '正式')}。",
        f"回复语言：{LANG.get(cfg['reply_language'], '自动')}。",
        f"正文不超过 {cfg['reply_max_length']} 字。",
        f"{'使用礼貌称呼' if cfg['include_greeting'] else '不要添加称呼'}。",
        f"{'在结尾添加落款' if cfg['include_signoff'] else '不要添加落款'}。",
    ]
    return "\n".join(rules)


def _offline_content(email, cfg: dict) -> str:
    greeting = f"{email.sender.split('@')[0]}，您好！" if cfg["include_greeting"] else ""
    signoff = "\n此致\n敬礼" if cfg["include_signoff"] else ""
    return (f"{greeting}关于「{email.subject}」的邮件已收到，"
            f"我会尽快处理并向您反馈。{signoff}")


def smart_reply(email_id: int) -> dict:
    cfg = load_settings()
    email = load_email(email_id)
    steps: list[dict] = []

    def add(name: str, title: str, detail, ok: bool = True) -> None:
        steps.append({"name": name, "title": title,
                      "detail": detail, "ok": ok})
        log(email_id, "reply_step", action=name,
            result=detail if isinstance(detail, str)
            else json.dumps(detail, ensure_ascii=False), success=ok)

    # 1. 开始
    add("start", "接收任务",
        {"email_id": email_id, "subject": email.subject,
         "intent": "待确认", "mode": cfg["app_mode"]})

    # 2. RAG 上下文检索
    context = ""
    if cfg["enable_rag_context"]:
        from tools.memory import recall
        memories = recall(email.subject, top_k=3)
        context = "\n".join(memories)
        add("retrieval", "检索相关记忆",
            {"hits": memories, "n": len(memories)}, ok=bool(memories))
    else:
        add("retrieval", "检索相关记忆", "已在设置中关闭 RAG 注入")

    # 3. 构建提示词
    system = _build_system(cfg)
    user_content = (f"发件人：{email.sender}\n主题：{email.subject}\n"
                    f"正文：{email.body}")
    if context:
        user_content += f"\n相关背景：\n{context}"
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": user_content}]
    add("prompt", "构建提示词",
        {"system": system, "user": user_content, "n_messages": len(messages)})

    # 4. 调用模型（含降级）
    degraded = False
    usage = {}
    latency = 0.0
    model = cfg["model_name"]
    content = ""
    try:
        from config import use_llm
        if not use_llm():
            raise RuntimeError("当前为离线模式")
        from intelligence.llm_client import chat_raw
        t0 = time.perf_counter()
        data = chat_raw(
            messages, temperature=cfg["temperature"],
            max_tokens=cfg["reply_max_length"], task_type="light")
        latency = round(time.perf_counter() - t0, 3)
        choice = data["choices"][0]
        content = choice["message"]["content"].strip()
        usage = data.get("usage", {})
        add("model", "调用大模型",
            {"model": model, "finish_reason": choice.get("finish_reason"),
             "raw_response": data, "latency_sec": latency, "usage": usage})
    except Exception as exc:  # noqa: BLE001
        degraded = True
        content = _offline_content(email, cfg)
        add("model", "模型调用失败，降级离线模板",
            {"error": str(exc), "fallback": content}, ok=False)

    # 5. 输出处理
    add("guard", "输出处理",
        {"length": len(content), "preview": content[:80]})

    # 6. 草稿落库
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO reply_drafts (email_id, content, status) VALUES (?, ?, 'draft')",
            [email_id, content])
        conn.commit()
        draft_id = cur.lastrowid
    add("persist", "保存为草稿", {"draft_id": draft_id, "status": "draft"})

    return {"email_id": email_id, "content": content, "draft_id": draft_id,
            "degraded": degraded, "model": model, "steps": steps,
            "usage": usage, "latency_sec": latency}
