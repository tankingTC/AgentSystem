"""状态机端到端验证（开发辅助）。"""
import json

from agent import state_machine
from db.database import get_conn
from scripts.init_db import main as init_main


def show(label: str) -> None:
    print(f"--- {label} ---")


def main() -> None:
    init_main(reset=True)

    show("处理 todo 邮件 id=9")
    print(json.dumps(state_machine.run(9), ensure_ascii=False, indent=2))

    with get_conn() as conn:
        req = conn.execute(
            "SELECT * FROM confirm_requests WHERE email_id=9"
        ).fetchone()
        print("确认请求:", dict(req))
        confirm_id = req["id"]

    show("用户批准该写操作")
    print(json.dumps(state_machine.decide(confirm_id, True), ensure_ascii=False))

    with get_conn() as conn:
        mail = conn.execute("SELECT * FROM emails WHERE id=9").fetchone()
        agent_todos = conn.execute(
            "SELECT * FROM todos WHERE email_id=9 AND source='agent'"
        ).fetchall()
        drafts = conn.execute(
            "SELECT * FROM reply_drafts WHERE email_id=9"
        ).fetchall()
        print("邮件状态:", mail["status"], "| 意图:", mail["intent"])
        print("系统待办:", [dict(t) for t in agent_todos])
        print("回复草稿:", [dict(t) for t in drafts])

    show("处理 meeting 邮件 id=17（不确认，应挂起）")
    print(json.dumps(state_machine.run(17), ensure_ascii=False))
    with get_conn() as conn:
        mail = conn.execute("SELECT * FROM emails WHERE id=17").fetchone()
        reqs = conn.execute(
            "SELECT * FROM confirm_requests WHERE email_id=17"
        ).fetchall()
        print("邮件状态:", mail["status"])
        print("确认队列:", [dict(r) for r in reqs])

    show("日志条数审计")
    with get_conn() as conn:
        n = conn.execute(
            "SELECT COUNT(*) FROM agent_logs WHERE email_id IN (9,17)"
        ).fetchone()[0]
        print("日志总数:", n)


if __name__ == "__main__":
    main()
