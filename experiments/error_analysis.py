"""错误分析：建立错误案例库并归类（对应论文 6.3）。

对比智能体真实预测与金标准，按意图错误/时间错误/待办缺失归类，
输出可在论文中引用的错误案例与改进建议。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

PRED = Path(__file__).parent / "real_predictions.json"
DATA = ROOT / "data" / "test_emails.json"


def main() -> None:
    with open(PRED, encoding="utf-8") as f:
        pred = json.load(f)
    with open(DATA, encoding="utf-8") as f:
        records = json.load(f)

    agent = pred["agent"]
    ids = pred["email_ids"]
    y_pred = agent["y_pred"]
    time_pred = agent["time_pred"]
    time_gold = agent["time_gold"]
    todo_pred = agent["todo_pred"]

    # 记录每封邮件对应的时间序列索引区间
    time_owner = []
    for i, rec in enumerate(records):
        for _ in rec.get("todos", []):
            time_owner.append(i)

    cases = []

    # 意图错误
    for i, (eid, yp) in enumerate(zip(ids, y_pred)):
        if yp != records[i]["intent"]:
            cases.append({"email_id": eid, "type": "intent_error",
                          "subject": records[i]["subject"],
                          "pred": yp, "gold": records[i]["intent"],
                          "suggestion": "补充区分性关键词或增加训练样本"})

    # 待办缺失
    for i, (eid, has_todo) in enumerate(zip(ids, todo_pred)):
        if records[i].get("todos") and not has_todo:
            cases.append({"email_id": eid, "type": "todo_missing",
                          "subject": records[i]["subject"],
                          "suggestion": "增强动作动词与祈使句识别"})

    # 时间错误（对齐的待办时间序列）
    for ti, (pp, gp) in enumerate(zip(time_pred, time_gold)):
        if pp != gp:
            ri = time_owner[ti] if ti < len(time_owner) else 0
            rec = records[ri]
            raw = rec["todos"][ti - time_owner.index(ri)
                                if False else 0].get("deadline_raw")
            cases.append({"email_id": rec["id"], "type": "time_error",
                          "subject": rec["subject"],
                          "pred": pp, "gold": gp, "raw": raw,
                          "suggestion": "完善相对星期与基准日期的映射规则"})

    type_count: dict[str, int] = {}
    for c in cases:
        type_count[c["type"]] = type_count.get(c["type"], 0) + 1

    out = Path(__file__).parent / "error_cases.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"type_count": type_count, "cases": cases}, f,
                  ensure_ascii=False, indent=2)

    print("错误类型统计:", type_count)
    for c in cases:
        print(f"- id={c['email_id']} {c['type']}: {c['subject']} "
              f"({c.get('pred')} vs {c.get('gold')})")
    print(f"\n共 {len(cases)} 个错误案例，已保存：{out}")


if __name__ == "__main__":
    main()
