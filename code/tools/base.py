"""工具基类与参数校验（对应论文 4.4、5.4）。

每个工具声明名称、描述、参数 JSON Schema 与读写分级；
执行前统一做类型与必填校验，构成模型的权限边界。
"""
from __future__ import annotations

from typing import Any, Callable

TYPE_MAP = {
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "array": list,
    "object": dict,
}


class ToolValidationError(Exception):
    pass


class Tool:
    def __init__(
        self,
        name: str,
        description: str,
        parameters: dict[str, Any],
        run_fn: Callable[[dict[str, Any]], dict[str, Any]],
        is_write: bool = False,
    ) -> None:
        self.name = name
        self.description = description
        self.parameters = parameters
        self.run_fn = run_fn
        self.is_write = is_write

    def validate(self, arguments: dict[str, Any]) -> None:
        if not isinstance(arguments, dict):
            raise ToolValidationError("参数必须是 JSON 对象")
        required = self.parameters.get("required", [])
        props = self.parameters.get("properties", {})
        for key in required:
            if key not in arguments or arguments[key] in (None, ""):
                raise ToolValidationError(f"缺少必填参数: {key}")
        for key, value in arguments.items():
            if key not in props:
                raise ToolValidationError(f"未声明的参数: {key}")
            expected = props[key].get("type")
            if expected and expected in TYPE_MAP and value is not None:
                if not isinstance(value, TYPE_MAP[expected]):
                    raise ToolValidationError(
                        f"参数 {key} 类型错误，期望 {expected}"
                    )

    def invoke(self, arguments: dict[str, Any]) -> dict[str, Any]:
        self.validate(arguments)
        return self.run_fn(arguments)

    def openai_schema(self) -> dict[str, Any]:
        """输出 OpenAI function calling 工具描述。"""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }
