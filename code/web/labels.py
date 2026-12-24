"""统一中文标签模块。

数据库与 badge 的 class 仍保留英文枚举（用于颜色与逻辑判断），
仅“展示文本”通过本模块按语境转换为中文。

注意：同一个英文值在不同语境下含义可能不同（如 pending 在待办中是
“待处理”，在确认请求中是“待确认”），因此提供按场景区分的转换函数，
而不是单一的全局字典。
"""
from __future__ import annotations

# 意图分类（emails.intent）
INTENT = {
    "notice": "通知",
    "todo": "待办",
    "meeting": "会议",
    "general": "普通",
}

# 邮件处理状态（emails.status）
EMAIL_STATUS = {
    "received": "已接收",
    "processing": "处理中",
    "waiting_confirm": "待确认",
    "processed": "已处理",
    "done": "已完成",
}

# 待办状态（todos.status）
TODO_STATUS = {
    "pending": "待处理",
    "in_progress": "进行中",
    "done": "已完成",
}

# 确认请求状态（confirm_requests.status）
CONFIRM_STATUS = {
    "pending": "待确认",
    "approved": "已批准",
    "rejected": "已拒绝",
}

# 草稿状态（reply_drafts.status）
DRAFT_STATUS = {
    "draft": "草稿",
    "sent": "已发送",
}

# 记忆类型（memory_chunks.mem_type）
MEM_TYPE = {
    "working": "工作记忆",
    "episodic": "情景记忆",
    "longterm": "长期记忆",
}

# 提醒状态（calendar_events.remind_status）
REMIND_STATUS = {
    "waiting": "待提醒",
    "fired": "已到点",
    "done": "已完成",
}

# 事件类型（calendar_events.kind）
KIND = {
    "event": "日程",
    "reminder": "提醒",
}

# 来源（todos.source）
SOURCE = {
    "agent": "智能体",
    "gold": "人工标注",
}


def _make(table: dict):
    def convert(value):
        if value is None:
            return ""
        return table.get(str(value), value)
    return convert


zh_intent = _make(INTENT)
zh_email = _make(EMAIL_STATUS)
zh_todo = _make(TODO_STATUS)
zh_confirm = _make(CONFIRM_STATUS)
zh_draft = _make(DRAFT_STATUS)
zh_mem = _make(MEM_TYPE)
zh_remind = _make(REMIND_STATUS)
zh_kind = _make(KIND)
zh_source = _make(SOURCE)
