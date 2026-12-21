"""提醒服务：到点扫描、逾期判定、状态流转与 set_reminder 落库测试。"""
import os
import tempfile
import unittest
from pathlib import Path

# 单元测试强制离线并使用独立测试库：保证可复现、零费用、不依赖网络
os.environ["APP_MODE"] = "offline"
os.environ.setdefault(
    "APP_DB_PATH",
    str(Path(tempfile.gettempdir()) / "agent_system_unittest.db"),
)

from db.database import get_conn  # noqa: E402
from scripts.init_db import main as init_main  # noqa: E402
from services.reminder_service import (get_overview, mark_done,  # noqa: E402
                                       scan_due)
from tools.calendar_tools import set_reminder  # noqa: E402

NOW = "2026-12-20T12:00"


class ReminderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_main(reset=True)

    def _status(self, reminder_id):
        with get_conn() as conn:
            row = conn.execute(
                "SELECT kind, remind_status FROM calendar_events WHERE id=?",
                [reminder_id],
            ).fetchone()
        return row["kind"], row["remind_status"]

    def test_set_reminder_is_waiting(self):
        out = set_reminder(
            {"title": "测试提醒-未来", "reminder_time": "2026-12-21T09:00"})
        kind, status = self._status(out["reminder_id"])
        self.assertEqual(kind, "reminder")
        self.assertEqual(status, "waiting")

    def test_scan_fires_due(self):
        out = set_reminder(
            {"title": "测试提醒-到点", "reminder_time": "2026-12-19T09:00"})
        rid = out["reminder_id"]
        fired = scan_due(NOW)
        self.assertIn(rid, [r["id"] for r in fired])
        _, status = self._status(rid)
        self.assertEqual(status, "fired")

    def test_future_keeps_waiting(self):
        out = set_reminder(
            {"title": "测试提醒-保持", "reminder_time": "2026-12-25T09:00"})
        scan_due(NOW)
        _, status = self._status(out["reminder_id"])
        self.assertEqual(status, "waiting")

    def test_overview_overdue_flag(self):
        out = set_reminder(
            {"title": "测试提醒-逾期", "reminder_time": "2026-12-18T08:00"})
        overview = get_overview(NOW)
        item = next(r for r in overview["due"] if r["id"] == out["reminder_id"])
        self.assertTrue(item["is_overdue"])

    def test_mark_done(self):
        out = set_reminder(
            {"title": "测试提醒-完成", "reminder_time": "2026-12-19T10:00"})
        rid = out["reminder_id"]
        self.assertEqual(mark_done(rid), 1)
        _, status = self._status(rid)
        self.assertEqual(status, "done")


if __name__ == "__main__":
    unittest.main()
