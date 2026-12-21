"""邮件统一数据结构（对应论文 5.2）。"""
from __future__ import annotations

from pydantic import BaseModel, Field


class Attachment(BaseModel):
    filename: str
    content_type: str = "application/octet-stream"
    text: str | None = None


class Email(BaseModel):
    id: int
    sender: str
    subject: str
    body: str
    recv_date: str
    attachments: list[Attachment] = Field(default_factory=list)

    @property
    def clean_text(self) -> str:
        return f"{self.subject}\n{self.body}"


class TodoItem(BaseModel):
    task: str
    owner: str | None = None
    deadline_raw: str | None = None
    deadline_iso: str | None = None
