"""状态机：写操作确认拦截、批准/拒绝、只读自动执行测试。"""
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

from agent import state_machine
from db.database import get_conn
from scripts.init_db import main as init_main


class StateMachineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_main(reset=True)

    def test_todo_flow_waits_confirm(self):
        out = state_machine.run(9)
        self.assertEqual(out["status"], "waiting_confirm")
        self.assertEqual(out["n_confirm"], 1)
        with get_conn() as conn:
            n_pending = conn.execute(
                "SELECT COUNT(*) FROM confirm_requests WHERE email_id=9 AND status='pending'"
            ).fetchone()[0]
        self.assertEqual(n_pending, 1)

    def test_approve_executes(self):
        with get_conn() as conn:
            row = conn.execute(
                "SELECT id FROM confirm_requests WHERE email_id=9 AND status='pending'"
            ).fetchone()
        if row is None:
            state_machine.run(9)
            with get_conn() as conn:
                row = conn.execute(
                    "SELECT id FROM confirm_requests WHERE email_id=9 AND status='pending'"
                ).fetchone()
        cid = row[0]
        state_machine.decide(cid, True)
        with get_conn() as conn:
            status = conn.execute(
                "SELECT status FROM emails WHERE id=9").fetchone()[0]
            n_todo = conn.execute(
                "SELECT COUNT(*) FROM todos WHERE email_id=9 AND source='agent'"
            ).fetchone()[0]
        self.assertEqual(status, "done")
        self.assertEqual(n_todo, 1)

    def test_reject_cancels(self):
        state_machine.run(10)
        with get_conn() as conn:
            cid = conn.execute(
                "SELECT id FROM confirm_requests WHERE email_id=10 AND status='pending'"
            ).fetchone()[0]
        state_machine.decide(cid, False)
        with get_conn() as conn:
            st = conn.execute(
                "SELECT status FROM confirm_requests WHERE id=?", [cid]
            ).fetchone()[0]
        self.assertEqual(st, "rejected")

    def test_notice_no_write(self):
        out = state_machine.run(1)
        self.assertEqual(out["status"], "done")
        self.assertEqual(out["n_confirm"], 0)


if __name__ == "__main__":
    unittest.main()
