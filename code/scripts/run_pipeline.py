"""对测试集逐封运行完整系统管线，输出真实预测（非 MOCK）。

流程：建库 → 逐封智能处理 → 自动批准全部写操作（评估场景模拟用户确认）
→ 汇总意图、待办存在性、时间解析、工具调用成功率与真实处理耗时。
输出：experiments/real_predictions.json
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from agent import state_machine
from db.database import get_conn
from scripts.init_db import main as init_main

OUT_PATH = Path(__file__).resolve().parents[2] / "experiments" / "real_predictions.json"


# ---------- 基线：粗糙规则（模拟"普通大模型直接问答"，无结构化闭环） ----------

def baseline_intent(text: str) -> str:
    if "会议" in text:
        return "meeting"
    if "通知" in text:
        return "notice"
    if "请" in text:
        return "todo"
    return "general"


def baseline_has_todo(text: str) -> int:
    if "无需回复" in text or "不用" in text:
        return 0
    return 1 if "请" in text else 0


def baseline_time(raw: str | None) -> str | None:
    # 基线只识别绝对日期，不处理相对时间
    if not raw:
        return None
    import re
    m = re.search(r"(\d{1,2})月(\d{1,2})日", raw)
    if not m:
        return None
    clock = re.search(r"(\d{1,2}):(\d{2})", raw)
    d = f"2026-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
    if clock:
        return f"{d}T{int(clock.group(1)):02d}:{clock.group(2)}"
    return d


def main() -> None:
    init_main(reset=True)

    with get_conn() as conn:
        email_ids = [r["id"] for r in conn.execute(
            "SELECT id FROM emails ORDER BY id").fetchall()]

    agent_y, agent_todo = [], []
    base_y, base_todo = [], []
    agent_cost, base_cost = [], []
    time_pred, time_gold = [], []
    base_time_pred = []

    for eid in email_ids:
        # ---- 智能体方案（真实计时） ----
        t0 = time.perf_counter()
        state_machine.run(eid)
        # 自动批准该邮件所有待确认写操作
        with get_conn() as conn:
            reqs = conn.execute(
                "SELECT id FROM confirm_requests WHERE email_id=? AND status='pending'",
                [eid],
            ).fetchall()
        for req in reqs:
            state_machine.decide(req["id"], True)
        agent_cost.append(time.perf_counter() - t0)

        with get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM emails WHERE id=?", [eid]).fetchone()
            agent_y.append(row["intent"])

            gold_rows = conn.execute(
                "SELECT * FROM todos WHERE email_id=? AND source='gold'",
                [eid],
            ).fetchall()

            # 系统产物：todo 类落 todos，meeting 类落 calendar_events
            if row["intent"] == "meeting":
                ev_rows = conn.execute(
                    "SELECT * FROM calendar_events WHERE email_id=? ORDER BY id",
                    [eid],
                ).fetchall()
                sys_iso = [r["start_time"] for r in ev_rows]
            else:
                t_rows = conn.execute(
                    "SELECT * FROM todos WHERE email_id=? AND source='agent'",
                    [eid],
                ).fetchall()
                sys_iso = [r["deadline_iso"] for r in t_rows]

            agent_todo.append(1 if sys_iso else 0)

            # 时间解析：系统产物 vs 金标准，逐封对齐
            for i, g in enumerate(gold_rows):
                time_gold.append(g["gold_deadline_iso"])
                time_pred.append(sys_iso[i] if i < len(sys_iso) else None)
                base_time_pred.append(baseline_time(g["deadline_raw"]))

        # ---- 基线方案（真实计时） ----
        t0 = time.perf_counter()
        text = row["subject"] + row["body"]
        base_y.append(baseline_intent(text))
        base_todo.append(baseline_has_todo(text))
        base_cost.append(time.perf_counter() - t0)

    # ---- 工具调用成功率（来自真实日志） ----
    with get_conn() as conn:
        total_call = conn.execute(
            "SELECT COUNT(*) FROM agent_logs WHERE node='tool_call'"
        ).fetchone()[0]
        ok_call = conn.execute(
            "SELECT COUNT(*) FROM agent_logs WHERE node='tool_call' AND success=1"
        ).fetchone()[0]
    tool_success = ok_call / total_call if total_call else 0.0

    payload = {
        "email_ids": email_ids,
        "agent": {
            "y_pred": agent_y, "todo_pred": agent_todo,
            "time_pred": time_pred, "time_gold": time_gold,
            "tool_call_success": round(tool_success, 4),
            "cost_mean_sec": round(sum(agent_cost) / len(agent_cost), 4),
        },
        "baseline": {
            "y_pred": base_y, "todo_pred": base_todo,
            "time_pred": base_time_pred, "time_gold": time_gold,
            "tool_call_success": None,
            "cost_mean_sec": round(sum(base_cost) / len(base_cost), 6),
        },
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"真实预测已写出: {OUT_PATH}")
    print(json.dumps(payload["agent"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
