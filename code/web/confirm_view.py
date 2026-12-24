"""确认请求可读化：把英文工具名与 JSON 参数转为中文可读描述。

仅用于展示层，不改变写操作仍需逐条人工确认、逐条落库执行的核心语义。
"""
from __future__ import annotations

import json

from web import labels, timefmt

# 工具中文名
TOOL_CN = {
    "create_calendar_event": "创建日程",
    "set_reminder": "设置提醒",
    "create_task": "创建待办",
    "update_task_status": "更新待办状态",
    "send_mail": "发送邮件",
    "draft_reply": "草拟回复",
    "search_mail": "检索邮件",
}

# 参数字段中文名
FIELD_CN = {
    "title": "标题",
    "start_time": "开始时间",
    "end_time": "结束时间",
    "reminder": "提醒时间",
    "reminder_time": "提醒时间",
    "task": "任务内容",
    "owner": "责任人",
    "deadline_raw": "截止时间（原文）",
    "deadline_iso": "截止时间",
    "email_id": "来源邮件",
    "task_id": "目标待办",
    "status": "新状态",
    "to": "收件人",
    "content": "内容",
    "keyword": "关键词",
}

# 这些字段的值需要做友好化/二次翻译
TIME_FIELDS = {"start_time", "end_time", "reminder", "reminder_time",
               "deadline_iso"}


def _format_value(key: str, value):
    if key == "status":
        return labels.zh_todo(value)
    if key in TIME_FIELDS:
        return timefmt.friendly(value)
    return value


def describe_confirm(tool_name: str, arguments_str: str) -> dict:
    """把一条确认请求解析为 {tool_cn, fields, raw}。"""
    try:
        args = json.loads(arguments_str)
        if not isinstance(args, dict):
            raise ValueError("参数不是对象")
    except (ValueError, TypeError):
        return {"tool_cn": TOOL_CN.get(tool_name, tool_name),
                "fields": [], "raw": arguments_str, "ok": False}

    fields = []
    for key, value in args.items():
        fields.append({
            "key": key,
            "label": FIELD_CN.get(key, key),
            "value": _format_value(key, value),
            "is_mail_link": key == "email_id",
        })
    return {"tool_cn": TOOL_CN.get(tool_name, tool_name),
            "fields": fields, "raw": arguments_str, "ok": True}


def tool_cn(tool_name: str) -> str:
    return TOOL_CN.get(tool_name, tool_name)


# ---------- 执行结果可读化 ----------

def _line(label: str, value) -> dict:
    return {"label": label, "value": value}


def describe_result(tool_name: str, result, approved: bool = True) -> dict:
    """把工具执行返回值（或拒绝动作）转为中文可读反馈。

    返回 {level: ok|warn|reject, head, lines}，lines 为 {label, value}。
    """
    if not approved:
        return {"level": "reject", "head": "已拒绝，未执行任何操作",
                "lines": []}
    if not isinstance(result, dict):
        return {"level": "ok", "head": "执行完成", "lines": []}

    st = result.get("status")

    if tool_name == "create_task" and st == "created":
        dl = result.get("deadline_iso")
        return {"level": "ok",
                "head": f"已创建待办 # {result.get('task_id')}",
                "lines": [
                    _line("任务内容", result.get("task")),
                    _line("截止时间",
                          timefmt.friendly(dl) if dl else "未指定")]}

    if st == "duplicate_skipped":
        return {"level": "warn",
                "head": "检测到重复任务，已自动跳过",
                "lines": [_line("任务内容", result.get("task"))]}

    if tool_name == "create_calendar_event" and st == "created":
        return {"level": "ok",
                "head": f"已创建日程 # {result.get('event_id')}",
                "lines": [
                    _line("标题", result.get("title")),
                    _line("开始时间",
                          timefmt.friendly(result.get("start_time")))]}

    if st == "conflict":
        return {"level": "warn",
                "head": "时间冲突，未创建日程",
                "lines": [
                    _line("标题", result.get("title")),
                    _line("冲突对象",
                          f"日程 # {result.get('conflict_with')}")]}

    if st == "reminder_set":
        return {"level": "ok",
                "head": f"已设置提醒 # {result.get('reminder_id')}",
                "lines": [
                    _line("标题", result.get("title")),
                    _line("提醒时间",
                          timefmt.friendly(result.get("reminder_time")))]}

    if tool_name == "update_task_status":
        return {"level": "ok",
                "head": f"待办 # {result.get('task_id')} 状态已更新",
                "lines": [_line("新状态",
                                labels.zh_todo(result.get("status")))]}

    if tool_name == "send_mail":
        real = "mock" not in str(st)
        return {"level": "ok",
                "head": "邮件已发送（真实 SMTP）" if real
                        else "邮件已发送（模拟 SMTP）",
                "lines": [
                    _line("收件人", result.get("to")),
                    _line("消息 ID", result.get("message_id"))]}

    return {"level": "ok", "head": "执行完成",
            "lines": [_line(k, v) for k, v in result.items()]}
