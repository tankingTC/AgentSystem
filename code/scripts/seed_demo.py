# -*- coding: utf-8 -*-
"""演示数据填充：用离线状态机逐封处理邮件并（可选）保留少量待确认项。

与 run_pipeline.py 的区别：本脚本只填充数据库用于工作台演示，
不计算实验指标、不覆盖 experiments/ 下的预测与图表文件。

用法（在 code 目录、离线模式）：
    $env:APP_MODE="offline"; python -m scripts.seed_demo
    $env:APP_MODE="offline"; python -m scripts.seed_demo --hold 9,17
"""
from __future__ import annotations

import argparse

from agent import state_machine
from db.database import get_conn
from tools import memory


def pending_ids(email_id: int) -> list[int]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id FROM confirm_requests "
            "WHERE email_id=? AND status='pending' ORDER BY id",
            [email_id],
        ).fetchall()
    return [r["id"] for r in rows]


def main(hold: set[int]) -> None:
    with get_conn() as conn:
        email_ids = [r["id"] for r in conn.execute(
            "SELECT id FROM emails ORDER BY id").fetchall()]

    for eid in email_ids:
        try:
            state_machine.run(eid)
        except Exception as exc:  # noqa: BLE001
            print(f"[邮件 {eid}] 处理异常: {exc}")
            continue

        if eid not in hold:
            # 批准该邮件产生的全部写操作（多步工具链时循环到无待确认）
            for _ in range(10):
                cids = pending_ids(eid)
                if not cids:
                    break
                for cid in cids:
                    state_machine.decide(cid, True)

        try:
            memory.build_memory(eid)
        except Exception as exc:  # noqa: BLE001
            print(f"[邮件 {eid}] 记忆构建失败: {exc}")

        tag = "保留待确认" if eid in hold else "已处理并批准"
        print(f"[邮件 {eid}] {tag}")

    with get_conn() as conn:
        def cnt(sql: str) -> int:
            return conn.execute(sql).fetchone()[0]
        print("---- 演示数据汇总 ----")
        print("待办(agent):", cnt("SELECT COUNT(*) FROM todos WHERE source='agent'"))
        print("日程:", cnt("SELECT COUNT(*) FROM calendar_events"))
        print("待确认:", cnt("SELECT COUNT(*) FROM confirm_requests WHERE status='pending'"))
        print("已批准:", cnt("SELECT COUNT(*) FROM confirm_requests WHERE status='approved'"))
        print("记忆块:", cnt("SELECT COUNT(*) FROM memory_chunks"))
        print("日志:", cnt("SELECT COUNT(*) FROM agent_logs"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--hold", default="9,17",
                    help="逗号分隔、保留为待确认状态的邮件 id")
    args = ap.parse_args()
    hold = {int(x) for x in args.hold.split(",") if x.strip()}
    main(hold)
