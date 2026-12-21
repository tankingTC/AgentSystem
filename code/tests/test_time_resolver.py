"""时间解析器单元测试。"""
import os
import unittest

os.environ["APP_MODE"] = "offline"

from intelligence.time_resolver import resolve_time

BASE = "2026-11-05"  # 周四


class TimeResolverTest(unittest.TestCase):
    def test_absolute_date(self):
        self.assertEqual(resolve_time("11月10日前", BASE), "2026-11-10")
        self.assertEqual(resolve_time("11月25日9:30", BASE),
                         "2026-11-25T09:30")

    def test_relative_week(self):
        self.assertEqual(resolve_time("本周五17:00", BASE),
                         "2026-11-06T17:00")
        self.assertEqual(resolve_time("下周一14:00", BASE),
                         "2026-11-09T14:00")
        self.assertEqual(resolve_time("下周三15:00", BASE),
                         "2026-11-11T15:00")

    def test_today_tomorrow(self):
        self.assertEqual(resolve_time("今天16:30", BASE),
                         "2026-11-05T16:30")
        self.assertEqual(resolve_time("明天上午9:15", BASE),
                         "2026-11-06T09:15")
        self.assertEqual(resolve_time("明天下午3点前", BASE),
                         "2026-11-06T15:00")

    def test_month_end(self):
        self.assertEqual(resolve_time("月底前", BASE), "2026-11-30")

    def test_unresolved(self):
        self.assertIsNone(resolve_time("找个合适的时间", BASE))


if __name__ == "__main__":
    unittest.main()
