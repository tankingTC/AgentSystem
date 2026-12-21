"""LLM-as-judge 摘要质量评分（对应论文 6.3）。

对系统摘要调用评审模型，从相关性/完整性/简洁性打分；
离线无密钥时输出占位并标注，接入真实模型后自动给出分数。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

DATA = ROOT / "data" / "test_emails.json"


def main() -> None:
    with open(DATA, encoding="utf-8") as f:
        records = json.load(f)

    from config import use_llm
    from intelligence import offline_engine
    from intelligence.llm_client import llm_judge

    rows = []
    for rec in records:
        summary = offline_engine.summarize(rec["body"])
        score = llm_judge(summary)
        rows.append({"email_id": rec["id"], "summary": summary, "score": score})

    if use_llm():
        rel = [r["score"].get("relevance", 0) for r in rows]
        print(f"评审模型真实评分，相关性均值：{sum(rel)/len(rel):.2f}")
    else:
        print("当前离线：评审接口已就绪，配置密钥后自动输出真实分数")

    out = Path(__file__).parent / "judge_results.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"llm_enabled": use_llm(), "rows": rows}, f,
                  ensure_ascii=False, indent=2)
    print("样例:", rows[0])
    print(f"已保存：{out}")


if __name__ == "__main__":
    main()
