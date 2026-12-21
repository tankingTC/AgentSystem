"""运行时设置中心：模型选择与系统功能开关，持久化到 runtime_settings.json。

与 .env 的关系：.env 提供启动基础配置，本模块保存用户在「设置」页的
热更新选择，优先级更高；保存后立即生效，无需重启。
"""
from __future__ import annotations

import json
from pathlib import Path

from config import CODE_DIR, MODEL_NAME

STORE = CODE_DIR / "runtime_settings.json"

DEFAULTS = {
    "model_name": MODEL_NAME,
    "app_mode": "auto",
    "enable_injection_guard": True,
    "enable_masking": True,
    "enable_rate_limit": True,
    "confidence_threshold": 0.6,
    # ---- 回复生成设置 ----
    "reply_tone": "formal",          # formal 正式 / concise 简洁 / friendly 友好
    "reply_language": "auto",        # zh / en / auto
    "reply_max_length": 200,
    "temperature": 0.7,
    "enable_rag_context": True,      # 回复时注入相关记忆
    "include_greeting": True,        # 礼貌称呼
    "include_signoff": True,         # 落款
}


def load() -> dict:
    data = dict(DEFAULTS)
    if STORE.exists():
        try:
            data.update(json.loads(STORE.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            pass
    return data


def save(updates: dict) -> dict:
    data = load()
    for key in DEFAULTS:
        if key in updates:
            data[key] = updates[key]
    # 类型规整
    data["confidence_threshold"] = float(data["confidence_threshold"])
    data["temperature"] = float(data["temperature"])
    data["reply_max_length"] = int(data["reply_max_length"])
    STORE.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                     encoding="utf-8")
    apply_model(data["model_name"])
    return data


def get(key: str):
    return load()[key]


def active_model() -> str:
    return load().get("model_name") or MODEL_NAME


def llm_override() -> bool | None:
    """app_mode 到 use_llm 覆盖：llm→True，offline→False，auto→None。"""
    mode = load().get("app_mode", "auto")
    return {"llm": True, "offline": False}.get(mode)


def apply_model(model_name: str) -> None:
    """通知 LLM 客户端清空模型缓存，切换到新模型。"""
    try:
        from intelligence import llm_client
        llm_client._model_cache.clear()
        llm_client._model_cache["chat"] = model_name
        llm_client._model_cache["model_light"] = model_name
        llm_client._model_cache["model_heavy"] = model_name
    except Exception:
        pass
