"""提示词中心：集中管理、版本化，支持在线/离线两套模板。

所有 LLM 提示词统一在此维护，避免散落在业务代码中；
新增版本只追加 PROMPT_VERSION，保证实验可追溯。
"""
from __future__ import annotations

from string import Template

PROMPT_VERSION = "v2.0"

INTENT_LABELS = ("general", "notice", "todo", "meeting")

CLASSIFY_SYS = """你是邮件意图分类器。只在标签集合 $labels 中选择一个：
- general：普通沟通、问候、资料分享、咨询等无明确任务
- notice：正式通知、公告、安排
- todo：要求执行/提交/完成的具体任务
- meeting：会议、培训、站会等事件安排
严格返回 JSON：{"intent": 标签, "confidence": 0到1的小数, "reason": "简短依据"}
不要输出标签以外的内容。"""

SUMMARIZE_SYS = """你是邮件摘要助手。用一句不超过80字的中文概括邮件，
保留动作、责任人与时间信息。只返回摘要文本。"""

EXTRACT_SYS = """你是待办信息抽取器。抽取邮件中的全部待办，严格返回 JSON：
{"todos": [{"task": "任务内容", "owner": "责任人，无则null",
"deadline_raw": "原始时间表达，无则null"}]}
没有待办时返回 {"todos": []}。"""

PLAN_SYS = """你是邮件处理智能体的规划节点。依据邮件意图与结构化抽取结果，
从给定工具中选择必要动作，只调用已注册工具；写操作会被人工拦截，可放心规划。
优先复用已有待办/日程，避免重复创建。"""

REFLECT_SYS = """你是智能体反思节点。对照原始目标判断工具结果是否满足要求：
严格返回 JSON：{"goal_met": true或false, "assessment": "简短判断",
"next_hint": "若未完成，给出下一步提示，否则null"}。"""

FIX_SYS = """工具执行返回了校验错误，请根据错误信息修正参数，
严格返回 JSON：{"arguments": {修正后的参数对象}}。"""

JUDGE_SYS = """你是评审，对邮件摘要/回复的质量从相关性、完整性、简洁性
三个维度各打1-5分，严格返回 JSON：
{"relevance": n, "completeness": n, "conciseness": n, "comment": "一句话评语"}。"""


def render(name: str, **kwargs) -> str:
    templates = {
        "classify": CLASSIFY_SYS,
        "summarize": SUMMARIZE_SYS,
        "extract": EXTRACT_SYS,
        "plan": PLAN_SYS,
        "reflect": REFLECT_SYS,
        "fix": FIX_SYS,
        "judge": JUDGE_SYS,
    }
    return Template(templates[name]).safe_substitute(kwargs)
