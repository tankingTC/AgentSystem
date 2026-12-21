"""OpenAI 兼容大模型客户端（优化版）。

能力：/models 自动探测、三厂商预设、按任务多模型路由、函数调用、
结构化 JSON、嵌入、用量与成本计量、熔断降级、流式输出、反思与参数修复。
任何外部失败自动降级到离线引擎，保证系统不中断。
"""
from __future__ import annotations

import json
import os
import time

import httpx

from config import (API_BASE_URL, API_KEY, HTTP_TIMEOUT, MAX_RETRIES,
                    MODEL_NAME, PRESET_PROVIDERS)
from db.database import get_conn, log
from ingestion.models import Email, TodoItem
from intelligence import offline_engine, prompts
from intelligence.output_guard import robust_json_loads, safe_parse
from intelligence.time_resolver import resolve_time

_endpoint_cache: dict = {}
_model_cache: dict[str, str] = {}


class LLMUnavailable(Exception):
    pass


# ---------- 熔断器 ----------

class CircuitBreaker:
    def __init__(self, threshold: int = 5, cooldown: float = 30) -> None:
        self.fails = 0
        self.threshold = threshold
        self.cooldown = cooldown
        self.opened_at = 0.0

    def allow(self) -> bool:
        if self.fails < self.threshold:
            return True
        if time.time() - self.opened_at > self.cooldown:
            self.fails = 0  # 半开试探
            return True
        return False

    def record(self, ok: bool) -> None:
        if ok:
            self.fails = 0
        else:
            self.fails += 1
            if self.fails >= self.threshold:
                self.opened_at = time.time()


breaker = CircuitBreaker()


# ---------- 端点解析 ----------

def _provider_by_name() -> dict | None:
    name = os.getenv("PROVIDER", "").lower()
    return next((p for p in PRESET_PROVIDERS if p["name"] == name), None)


def resolve_endpoint() -> tuple[str, str, dict | None]:
    if _endpoint_cache:
        return (_endpoint_cache["base"], _endpoint_cache["key"],
                _endpoint_cache["provider"])
    provider = _provider_by_name()
    base = API_BASE_URL or (provider["base_url"] if provider else "")
    if not base or not API_KEY:
        raise LLMUnavailable("未配置 API 地址或密钥")
    _endpoint_cache.update(base=base, key=API_KEY, provider=provider)
    return base, API_KEY, provider


def _headers(key: str) -> dict:
    return {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}


# ---------- 模型探测 ----------

def list_remote_models() -> list[str]:
    base, key, _ = resolve_endpoint()
    resp = httpx.get(f"{base}/models", headers=_headers(key), timeout=HTTP_TIMEOUT)
    resp.raise_for_status()
    return [m["id"] for m in resp.json().get("data", []) if "id" in m]


def _is_chat(model_id: str) -> bool:
    bad = ("embedding", "whisper", "tts", "moderation", "vision",
           "reasoner", "rerank", "image")
    return not any(b in model_id.lower() for b in bad)


def pick_chat_model() -> str:
    if _model_cache.get("chat"):
        return _model_cache["chat"]
    try:
        from app_settings import active_model
        chosen = active_model()
    except Exception:
        chosen = MODEL_NAME
    if chosen:
        _model_cache["chat"] = chosen
        return chosen
    remote = list_remote_models()
    base, key, provider = resolve_endpoint()
    if provider:
        for pref in provider["chat_models"]:
            if pref in remote:
                _model_cache["chat"] = pref
                return pref
    chats = [m for m in remote if _is_chat(m)]
    if not chats:
        raise LLMUnavailable("无可用对话模型")
    _model_cache["chat"] = chats[0]
    return chats[0]


# 任务级别模型偏好（轻量/重量）
LIGHT_PREF = ("glm-4-flash", "qwen-turbo", "deepseek-chat")
HEAVY_PREF = ("glm-4-plus", "qwen-plus", "deepseek-chat")


def route_model(task_type: str = "light") -> str:
    """按任务复杂度选择模型；显式指定 MODEL_NAME 时全任务统一使用它。"""
    cache_key = f"model_{task_type}"
    if _model_cache.get(cache_key):
        return _model_cache[cache_key]
    try:
        from app_settings import active_model
        chosen = active_model()
    except Exception:
        chosen = MODEL_NAME
    if chosen:
        _model_cache[cache_key] = chosen
        return chosen
    remote = list_remote_models()
    prefs = HEAVY_PREF if task_type == "heavy" else LIGHT_PREF
    for pref in prefs:
        if pref in remote:
            _model_cache[cache_key] = pref
            return pref
    chosen = pick_chat_model()
    _model_cache[cache_key] = chosen
    return chosen


def pick_embedding_model() -> str | None:
    if "embedding" in _model_cache:
        return _model_cache["embedding"]
    try:
        remote = list_remote_models()
    except Exception:
        return None
    base, key, provider = resolve_endpoint()
    if provider:
        for pref in provider["embedding_models"]:
            if pref in remote:
                _model_cache["embedding"] = pref
                return pref
    emb = [m for m in remote if "embedding" in m.lower()]
    _model_cache["embedding"] = emb[0] if emb else None
    return _model_cache["embedding"]


# ---------- 基础调用（计量 + 熔断） ----------

def _post(path: str, payload: dict) -> dict:
    if not breaker.allow():
        raise LLMUnavailable("熔断器打开，暂时降级")
    base, key, _ = resolve_endpoint()
    last_exc: Exception | None = None
    for _ in range(MAX_RETRIES + 1):
        t0 = time.perf_counter()
        try:
            resp = httpx.post(f"{base}{path}", headers=_headers(key),
                              json=payload, timeout=HTTP_TIMEOUT)
            resp.raise_for_status()
            data = resp.json()
            breaker.record(True)
            _meter(payload, data, time.perf_counter() - t0)
            return data
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            breaker.record(False)
    raise LLMUnavailable(f"接口失败: {last_exc}")


def _meter(payload: dict, data: dict, latency: float) -> None:
    try:
        from tools.metering import record_usage
        usage = data.get("usage", {})
        record_usage(payload.get("model", "unknown"),
                    usage.get("prompt_tokens", 0),
                    usage.get("completion_tokens", 0), latency)
    except Exception:
        pass


def chat(messages: list[dict], tools: list | None = None,
         json_mode: bool = False, task_type: str = "light") -> dict:
    payload: dict = {"model": route_model(task_type), "messages": messages}
    if tools:
        payload["tools"] = tools
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    data = _post("/chat/completions", payload)
    return data["choices"][0]["message"]


def chat_raw(messages: list[dict], temperature: float = 0.7,
             max_tokens: int | None = None, task_type: str = "light") -> dict:
    """返回完整响应 JSON（含 choices/usage/finish_reason），用于流程日志。"""
    payload: dict = {"model": route_model(task_type),
                     "messages": messages, "temperature": temperature}
    if max_tokens:
        payload["max_tokens"] = max_tokens
    return _post("/chat/completions", payload)


def chat_stream(messages: list[dict], task_type: str = "light"):
    """SSE 流式生成器：逐块产出文本。"""
    base, key, _ = resolve_endpoint()
    payload = {"model": route_model(task_type), "messages": messages,
               "stream": True}
    with httpx.stream("POST", f"{base}/chat/completions",
                      headers=_headers(key), json=payload,
                      timeout=HTTP_TIMEOUT) as resp:
        for line in resp.iter_lines():
            if line and line.startswith("data:"):
                chunk = line[5:].strip()
                if chunk and chunk != "[DONE]":
                    try:
                        delta = json.loads(chunk)["choices"][0]["delta"]
                        if delta.get("content"):
                            yield delta["content"]
                    except Exception:
                        continue


def embed(texts: list[str]) -> list[list[float]] | None:
    model = pick_embedding_model()
    if not model:
        return None
    try:
        data = _post("/embeddings", {"model": model, "input": texts})
        return [i["embedding"] for i in data["data"]]
    except LLMUnavailable:
        return None


# ---------- 业务函数（带降级） ----------

def _safe(fn, fallback):
    try:
        return fn()
    except LLMUnavailable as exc:
        log(None, "fallback", result=str(exc), success=False)
        return fallback()


def llm_classify(email: Email) -> tuple[str, float]:
    def _do() -> tuple[str, float]:
        msg = chat([
            {"role": "system", "content": prompts.render(
                "classify", labels=", ".join(offline_engine.INTENT_LABELS))},
            {"role": "user", "content": email.clean_text}], json_mode=True)
        parsed = safe_parse(msg["content"], ["intent"],
                           fallback={"intent": None, "confidence": 0.0})
        if parsed["intent"] not in offline_engine.INTENT_LABELS:
            raise LLMUnavailable("非法意图")
        return parsed["intent"], float(parsed.get("confidence", 0.8))
    return _safe(_do, lambda: (
        offline_engine.classify_intent(email.clean_text), 0.0))


def llm_summarize(email: Email) -> str:
    def _do() -> str:
        msg = chat([
            {"role": "system", "content": prompts.render("summarize")},
            {"role": "user", "content": email.clean_text}])
        return msg["content"].strip()
    return _safe(_do, lambda: offline_engine.summarize(email.body))


def llm_extract(email: Email) -> list[TodoItem]:
    def _do() -> list[TodoItem]:
        msg = chat([
            {"role": "system", "content": prompts.render("extract")},
            {"role": "user", "content": email.clean_text}], json_mode=True)
        raw = safe_parse(msg["content"], [], defaults={"todos": []})
        items = []
        for r in raw.get("todos", []):
            dl = r.get("deadline_raw")
            items.append(TodoItem(
                task=r["task"], owner=r.get("owner"), deadline_raw=dl,
                deadline_iso=resolve_time(dl, email.recv_date) if dl else None))
        return items
    return _safe(_do, lambda: offline_engine.extract_todos(email))


def llm_plan_actions(email: Email, todo_items: list,
                     tool_schemas: list) -> list[dict]:
    def _do() -> list[dict]:
        message = chat([
            {"role": "system", "content": prompts.render("plan")},
            {"role": "user", "content": json.dumps(
                {"email": email.model_dump(),
                 "todos": [t.model_dump() for t in todo_items]},
                ensure_ascii=False)}], tools=tool_schemas, task_type="heavy")
        calls = message.get("tool_calls")
        if not calls:
            raise LLMUnavailable("模型未返回工具调用")
        return [{"tool": c["function"]["name"],
                 "arguments": json.loads(c["function"]["arguments"])}
                for c in calls]
    return _safe(_do, lambda: _offline(email, todo_items))


def llm_reflect(goal: str, observations: list) -> tuple[bool, str]:
    message = chat([
        {"role": "system", "content": prompts.render("reflect")},
        {"role": "user", "content": json.dumps(
            {"goal": goal, "observations": observations},
            ensure_ascii=False)}], json_mode=True, task_type="heavy")
    parsed = safe_parse(message["content"], ["goal_met"],
                        fallback={"goal_met": False, "assessment": "解析失败"})
    return bool(parsed["goal_met"]), parsed.get("assessment", "")


def llm_fix_arguments(tool_name: str, arguments: dict,
                      error: str) -> dict:
    message = chat([
        {"role": "system", "content": prompts.render("fix")},
        {"role": "user", "content": json.dumps(
            {"tool": tool_name, "arguments": arguments, "error": error},
            ensure_ascii=False)}], json_mode=True, task_type="heavy")
    parsed = safe_parse(message["content"], ["arguments"],
                        fallback={"arguments": arguments})
    return parsed["arguments"]


def llm_judge(text: str) -> dict:
    def _do() -> dict:
        message = chat([
            {"role": "system", "content": prompts.render("judge")},
            {"role": "user", "content": text}], json_mode=True)
        return safe_parse(message["content"], ["relevance"],
                          fallback={"relevance": 0, "comment": "解析失败"})
    return _safe(_do, lambda: {"relevance": 0, "comment": "离线未评分"})


def _offline(email: Email, todo_items: list) -> list[dict]:
    from agent.state_machine import _offline_plan
    return _offline_plan(email, todo_items)
