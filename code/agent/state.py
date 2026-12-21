"""智能体会话状态（对应论文 4.3 状态机，含反思与子任务）。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# 置信度低于该阈值时触发 LLM 复核或人工确认
CONFIDENCE_THRESHOLD = 0.6


@dataclass
class AgentState:
    email_id: int
    messages: list[dict[str, Any]] = field(default_factory=list)
    intent: str | None = None
    confidence: float = 0.0
    summary: str | None = None
    subtasks: list[dict[str, Any]] = field(default_factory=list)
    observations: list[dict[str, Any]] = field(default_factory=list)
    pending_actions: list[dict[str, Any]] = field(default_factory=list)
    steps: int = 0
    goal_met: bool = False
    status: str = "received"  # received/processing/waiting_confirm/done/failed
    error: str | None = None
