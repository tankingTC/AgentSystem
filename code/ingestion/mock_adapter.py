"""模拟邮件适配器：从本地 test_emails.json 读取（开发阶段默认）。"""
from __future__ import annotations

import json

from config import DATA_JSON
from ingestion.models import Email


class MockMailAdapter:
    def __init__(self, json_path=DATA_JSON) -> None:
        self.json_path = json_path

    def fetch_all(self) -> list[Email]:
        raw = json.loads(self.json_path.read_text(encoding="utf-8"))
        return [
            Email(
                id=item["id"],
                sender=item["sender"],
                subject=item["subject"],
                body=item["body"],
                recv_date=item["recv_date"],
            )
            for item in raw
        ]

    def fetch_gold(self) -> dict[int, dict]:
        """返回人工标注金标准（意图、待办、截止时间），供评估对齐。"""
        raw = json.loads(self.json_path.read_text(encoding="utf-8"))
        return {
            item["id"]: {
                "intent": item["intent"],
                "todos": item.get("todos", []),
            }
            for item in raw
        }
