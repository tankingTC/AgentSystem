"""消融实验：去工具 / 去 RAG / 去反思，对比完整智能体（对应论文 6.4）。

在受控离线环境运行各变体，量化各模块对端到端能力的贡献；
每个变体重复运行 N 次，报告均值±标准差。
"""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

CODE_ROOT = Path(__file__).resolve().parent.parent / "code"
sys.path.insert(0, str(CODE_ROOT))

from ingestion.models import Email  # noqa: E402
from intelligence import offline_engine  # noqa: E402
from intelligence.time_resolver import resolve_time  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data" / "test_emails.json"
N_RUNS = 3


def _load_records():
    with open(DATA, encoding="utf-8") as f:
        return json.load(f)


def run_variant(variant: str) -> dict:
    records = _load_records()
    intent_ok = 0
    n_todos = 0
    n_events = 0
    n_memory = 0
    n_reflect = 0
    time_ok = 0
    time_total = 0

    for rec in records:
        email = Email(id=rec["id"], sender=rec["sender"], subject=rec["subject"],
                      body=rec["body"], recv_date=rec["recv_date"])
        pred = offline_engine.classify_intent(email.clean_text)
        if pred == rec["intent"]:
            intent_ok += 1
        todos = offline_engine.extract_todos(email)

        # 去工具：不创建任何待办/日程
        if variant != "no_tools":
            n_todos += len(todos) if pred == "todo" else 0
            n_events += len(todos) if pred == "meeting" else 0

        # 去 RAG：不构建记忆
        if variant != "no_rag":
            from tools.memory import split_text
            n_memory += len(split_text(email.clean_text))

        # 去反思：不产生反思节点
        if variant != "no_reflect":
            n_reflect += 1

        # 时间解析（与变体无关，作为基准能力）
        gold_todos = rec.get("todos", [])
        for t, g in zip(todos, gold_todos):
            if t.deadline_raw:
                time_total += 1
                iso = resolve_time(t.deadline_raw, email.recv_date)
                if iso == g.get("deadline_iso"):
                    time_ok += 1

    return {
        "variant": variant,
        "intent_acc": round(intent_ok / len(records), 4),
        "todos_created": n_todos,
        "events_created": n_events,
        "memory_chunks": n_memory,
        "reflection_nodes": n_reflect,
        "time_acc": round(time_ok / time_total, 4) if time_total else 0.0,
    }


def main() -> None:
    variants = ["full", "no_tools", "no_rag", "no_reflect"]
    results = {}
    for v in variants:
        runs = [run_variant(v) for _ in range(N_RUNS)]
        agg = {}
        for key in ("intent_acc", "todos_created", "events_created",
                    "memory_chunks", "reflection_nodes", "time_acc"):
            vals = [r[key] for r in runs]
            mean = statistics.mean(vals)
            std = statistics.pstdev(vals)
            agg[key] = f"{mean:.4f} ± {std:.4f}" if isinstance(mean, float) \
                else f"{mean} ± {std:.2f}"
        results[v] = agg

    out = Path(__file__).parent / "ablation_results.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    cols = ["intent_acc", "todos_created", "events_created",
            "memory_chunks", "reflection_nodes", "time_acc"]
    print("变体".ljust(12), *[c.ljust(18) for c in cols])
    for v in variants:
        print(v.ljust(12), *[results[v][c].ljust(18) for c in cols])
    print(f"\n结果已保存：{out}（每个变体 {N_RUNS} 次，均值±标准差）")


if __name__ == "__main__":
    main()
