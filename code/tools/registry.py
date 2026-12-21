"""工具统一注册与调度（对应论文 4.4）。

模型只能调用已注册工具，调度前执行参数校验；
读写分级用于状态机决定是否拦截到人工确认。
"""
from __future__ import annotations

from tools.base import Tool
from tools.calendar_tools import create_calendar_event, set_reminder
from tools.mail_tools import draft_reply, search_mail, send_mail
from tools.task_tools import create_task, update_task_status

REGISTRY: dict[str, Tool] = {}


def _register(tool: Tool) -> None:
    REGISTRY[tool.name] = tool


def _build() -> None:
    _register(Tool(
        name="create_calendar_event",
        description="在日历中创建日程，包含标题、开始与结束时间",
        is_write=True,
        parameters={
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "start_time": {"type": "string"},
                "end_time": {"type": "string"},
                "reminder": {"type": "string"},
                "email_id": {"type": "integer"},
            },
            "required": ["title", "start_time"],
        },
        run_fn=create_calendar_event,
    ))
    _register(Tool(
        name="set_reminder",
        description="为任务或日程设置提醒时间",
        is_write=True,
        parameters={
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "reminder_time": {"type": "string"},
                "email_id": {"type": "integer"},
            },
            "required": ["title", "reminder_time"],
        },
        run_fn=set_reminder,
    ))
    _register(Tool(
        name="create_task",
        description="根据邮件内容新建待办任务，可带责任人与截止时间",
        is_write=True,
        parameters={
            "type": "object",
            "properties": {
                "task": {"type": "string"},
                "owner": {"type": "string"},
                "deadline_raw": {"type": "string"},
                "deadline_iso": {"type": "string"},
                "email_id": {"type": "integer"},
            },
            "required": ["task"],
        },
        run_fn=create_task,
    ))
    _register(Tool(
        name="update_task_status",
        description="更新待办任务的状态：pending/in_progress/done",
        is_write=True,
        parameters={
            "type": "object",
            "properties": {
                "task_id": {"type": "integer"},
                "status": {"type": "string"},
            },
            "required": ["task_id", "status"],
        },
        run_fn=update_task_status,
    ))
    _register(Tool(
        name="search_mail",
        description="按关键词检索历史邮件（只读）",
        is_write=False,
        parameters={
            "type": "object",
            "properties": {"keyword": {"type": "string"}},
            "required": ["keyword"],
        },
        run_fn=search_mail,
    ))
    _register(Tool(
        name="draft_reply",
        description="根据邮件内容草拟回复，保存为草稿，不直接发送",
        is_write=False,
        parameters={
            "type": "object",
            "properties": {
                "email_id": {"type": "integer"},
                "content": {"type": "string"},
            },
            "required": ["email_id", "content"],
        },
        run_fn=draft_reply,
    ))
    _register(Tool(
        name="send_mail",
        description="发送邮件（需人工确认后执行）",
        is_write=True,
        parameters={
            "type": "object",
            "properties": {
                "to": {"type": "string"},
                "content": {"type": "string"},
                "email_id": {"type": "integer"},
            },
            "required": ["to", "content"],
        },
        run_fn=send_mail,
    ))


_build()


def get_tool(name: str) -> Tool:
    if name not in REGISTRY:
        raise KeyError(f"未注册的工具: {name}")
    return REGISTRY[name]


def is_write(name: str) -> bool:
    return get_tool(name).is_write


def describe() -> list[dict]:
    """返回 OpenAI function calling 工具清单。"""
    return [t.openai_schema() for t in REGISTRY.values()]


def invoke(name: str, arguments: dict) -> dict:
    return get_tool(name).invoke(arguments)
