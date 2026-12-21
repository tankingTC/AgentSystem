"""结构化输出校验与修复（四级：解析→校验→带错重问→兜底）。"""
from __future__ import annotations

import json
import re
from typing import Any


class OutputError(Exception):
    pass


def robust_json_loads(text: str) -> Any:
    """从可能含解释文字或代码块的模型输出中提取 JSON。"""
    if not text:
        raise OutputError("空输出")
    # 代码块优先
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    candidate = m.group(1) if m else text
    candidate = candidate.strip()
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        pass
    # 退而求其次：截取第一个平衡花括号对象
    start = candidate.find("{")
    if start >= 0:
        depth = 0
        for i in range(start, len(candidate)):
            if candidate[i] == "{":
                depth += 1
            elif candidate[i] == "}":
                depth -= 1
                if depth == 0:
                    return json.loads(candidate[start:i + 1])
    # 数组兜底
    start, end = candidate.find("["), candidate.rfind("]")
    if 0 <= start < end:
        return json.loads(candidate[start:end + 1])
    raise OutputError(f"无法解析为 JSON: {text[:120]}")


def validate_keys(obj: Any, required: list[str],
                   defaults: dict[str, Any] | None = None) -> dict[str, Any]:
    if not isinstance(obj, dict):
        raise OutputError("输出不是 JSON 对象")
    for key in required:
        if key not in obj or obj[key] in (None, ""):
            raise OutputError(f"缺少字段: {key}")
    if defaults:
        for k, v in defaults.items():
            obj.setdefault(k, v)
    return obj


def safe_parse(text: str, required: list[str],
               defaults: dict[str, Any] | None = None,
               fallback: dict[str, Any] | None = None) -> dict[str, Any]:
    """带兜底的解析：失败且提供 fallback 时返回兜底，否则抛出。"""
    try:
        return validate_keys(robust_json_loads(text), required, defaults)
    except (OutputError, json.JSONDecodeError) as exc:
        if fallback is not None:
            return dict(fallback)
        raise OutputError(str(exc)) from exc
