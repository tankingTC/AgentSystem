"""工具注册、参数校验与权限分级测试。"""
import os
import unittest

os.environ["APP_MODE"] = "offline"

from tools import registry
from tools.base import ToolValidationError


class ToolsTest(unittest.TestCase):
    def test_all_registered(self):
        expected = {"create_calendar_event", "set_reminder", "create_task",
                    "update_task_status", "search_mail", "draft_reply",
                    "send_mail"}
        self.assertEqual(set(registry.REGISTRY), expected)

    def test_write_grading(self):
        self.assertTrue(registry.is_write("send_mail"))
        self.assertTrue(registry.is_write("create_task"))
        self.assertFalse(registry.is_write("search_mail"))
        self.assertFalse(registry.is_write("draft_reply"))

    def test_validation_missing_required(self):
        with self.assertRaises(ToolValidationError):
            registry.invoke("create_task", {"email_id": 1})

    def test_validation_unknown_arg(self):
        with self.assertRaises(ToolValidationError):
            registry.invoke("search_mail", {"keyword": "周报", "extra": 1})

    def test_validation_type_error(self):
        with self.assertRaises(ToolValidationError):
            registry.invoke("create_calendar_event",
                            {"title": "x", "start_time": 123})

    def test_readonly_invoke(self):
        out = registry.invoke("search_mail", {"keyword": "通知"})
        self.assertGreaterEqual(out["count"], 1)


if __name__ == "__main__":
    unittest.main()
