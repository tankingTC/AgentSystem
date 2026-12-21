"""离线智能引擎（无 API 时的兜底实现）。

规则分类、模板摘要、基于动作动词与时间词典的待办抽取；
与真实 LLM 共用相同的输出结构，保证双模式可无缝切换。
"""
from __future__ import annotations

import re
from functools import lru_cache

from ingestion.models import Email, TodoItem
from intelligence.time_resolver import resolve_time

INTENT_LABELS = ("general", "notice", "todo", "meeting")

# 会议事件强信号（"会议纪要"等存档场景单独排除）
MEETING_KEYS = ["会议", "开会", "评审会", "例会", "站会", "培训会", "总结会",
                "对接会", "会议室", "议程", "参会", "到场", "碰头会", "座谈",
                "视频会", "研讨", "召开", "举行"]
# 待办强动作动词：礼貌性的"请/留意/知悉/保存"不计入
TODO_KEYS = ["提交", "补交", "完成", "修改", "更新", "整理", "回传", "报送",
             "发给", "发送", "落实", "填写", "对接", "确认", "准备", "参加",
             "出席", "到场", "参会"]
# 正式通告强信号
NOTICE_KEYS = ["通知", "公告", "通告", "现将", "定于", "决定", "即日起",
               "安排如下", "放假", "作息", "截止至"]
# 弱化短语：说明邮件不含需要执行的任务
WEAKENING_KEYS = ["无需回复", "不用专门回复", "不用回复", "没有需要",
                  "无需处理", "不用再", "备用", "供存档", "参考", "有空看看",
                  "知悉即可", "不用专门"]

# 时间表达片段词典（用于抽取 deadline_raw）
TIME_PATTERNS = [
    r"下周[一二三四五六日天](?:\d{1,2}[:：]\d{2})?",
    r"本周[一二三四五六日天](?:\d{1,2}[:：]\d{2}|下班前)?",
    r"今天\s*\d{1,2}[:：]\d{2}",
    r"明天(?:上午|下午|中午)?\s*\d{1,2}(?:[:：]\d{2}|点(?:\d{1,2}分)?)?",
    r"\d{1,2}月\d{1,2}日(?:\d{1,2}[:：]\d{2})?",
    r"月底前?",
]

ACTION_VERBS = ["提交", "补交", "完成", "修改", "更新", "整理", "发送", "发给",
                "确认", "准备", "回传", "落实", "报送", "填写", "对接", "参加",
                "出席", "到场", "参会", "提醒"]


@lru_cache(maxsize=256)
def classify_intent(text: str) -> str:
    meeting_hits = [k for k in MEETING_KEYS if k in text]
    todo_hits = [k for k in TODO_KEYS if k in text]
    notice_hits = [k for k in NOTICE_KEYS if k in text]
    weakened = any(k in text for k in WEAKENING_KEYS)

    # "会议纪要"类存档：无召开/举行等事件动作时，清除会议信号
    if "纪要" in text and not any(k in text for k in ("召开", "举行", "参会", "到场")):
        meeting_hits = []

    # 会议事件优先级最高（会议邮件即使含准备/汇报动作仍归 meeting）
    if meeting_hits:
        return "meeting"
    # 待办需命中强动作动词；弱化语境下若无明确动作则不成立
    if todo_hits and not (weakened and len(todo_hits) == 0):
        return "todo"
    # 正式通告
    if notice_hits:
        return "notice"
    return "general"


@lru_cache(maxsize=256)
def summarize(text: str, max_len: int = 80) -> str:
    # 取首个完整小句，去掉称呼语，作为离线摘要
    cleaned = re.sub(r"^各位同事[：:]", "", text.strip())
    first = re.split(r"[。！？\n]", cleaned)[0]
    first = first.strip("，, ")
    if len(first) > max_len:
        first = first[:max_len].rstrip("，,") + "…"
    return first or text[:max_len]


def _find_deadline_raw(sentence: str) -> str | None:
    for pat in TIME_PATTERNS:
        m = re.search(pat, sentence)
        if m:
            return m.group(0).replace(" ", "")
    return None


def _extract_task_text(sentence: str) -> str:
    """剥离时间状语与礼貌用语，保留核心动作短语。"""
    s = sentence
    for pat in TIME_PATTERNS:
        s = re.sub(pat, "", s)
    s = re.sub(r"(请|麻烦|于|在|前|内|一下|注意[^，。]*)", "", s)
    s = s.strip("，,。. 的把")
    return s or sentence.strip("，,。.")


def extract_todos(email: Email) -> list[TodoItem]:
    intent = classify_intent(email.clean_text)
    if intent not in ("todo", "meeting"):
        return []

    sentences = [s for s in re.split(r"[。！？\n]", email.body) if s.strip()]
    items: list[TodoItem] = []
    for s in sentences:
        has_action = any(v in s for v in ACTION_VERBS) or intent == "meeting"
        if not has_action:
            continue
        deadline_raw = _find_deadline_raw(s)
        deadline_iso = (
            resolve_time(deadline_raw, email.recv_date) if deadline_raw else None
        )
        items.append(
            TodoItem(
                task=_extract_task_text(s),
                deadline_raw=deadline_raw,
                deadline_iso=deadline_iso,
            )
        )
    return items[:2]  # 每封邮件最多保留 2 条，避免噪声
