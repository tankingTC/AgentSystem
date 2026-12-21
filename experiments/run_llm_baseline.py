# -*- coding: utf-8 -*-
"""普通大模型零样本直答基线（开题/任务书对比项）。

与完整智能体的区别：单次 chat/completions 调用，无工具调用、无 RAG 记忆、
无状态机/反思/人工确认，时间由模型自行换算（不调用系统的 time_resolver）。

输入：data/test_emails.json（32 封，含意图与待办/时间金标准）
输出：
  experiments/llm_baseline_predictions.json       逐封原始输出、用量与评分明细
  experiments/figures/real/llm_baseline_results.json  汇总指标

安全：只 import config 读取 .env，不连接/初始化业务数据库，不执行 init_db，
因此不会删除开发库数据。密钥不打印、不落盘。

用法：
  python run_llm_baseline.py --ids 9      # 小样本验证
  python run_llm_baseline.py              # 全量 32 封
  python run_llm_baseline.py --limit 3
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

BASE = Path(__file__).resolve().parent
CODE = BASE.parent / "code"
sys.path.insert(0, str(CODE))

from config import (API_BASE_URL, API_KEY, HTTP_TIMEOUT, MAX_RETRIES,  # noqa: E402
                    MODEL_NAME)

DATA = BASE.parent / "data" / "test_emails.json"
PRED_OUT = BASE / "llm_baseline_predictions.json"
SUM_OUT = BASE / "figures" / "real" / "llm_baseline_results.json"

LABELS = ("general", "notice", "todo", "meeting")
WEEK_CN = ["一", "二", "三", "四", "五", "六", "日"]

SYSTEM_PROMPT = """你是邮件理解助手。请根据邮件内容和给定的接收日期，一次性完成意图分类、待办/会议事项抽取与时间换算。

意图标签（四选一）：
- general：普通沟通、问候、资料分享、咨询等无明确任务
- notice：正式通知、公告、制度或安排告知，通常不要求收件人提交具体交付物
- todo：要求收件人执行、提交、反馈或完成的具体任务
- meeting：会议、培训、评审、站会等有明确时间的事件安排

时间换算规则：以“接收日期”为今天（周一为一周起点）；“下周X”取下个自然周的该星期几，“本周X/周X”取当前自然周内该星期几（可能已过）；“明天”为次日；“月底”取当月最后一天；“下班前”按 18:00；只有日期没有时刻时使用 YYYY-MM-DD，有时刻使用 YYYY-MM-DDTHH:MM（24 小时制）；无法确定具体日期时 deadline_iso 返回 null，但仍在 deadline_raw 保留原文。

只抽取需要收件人执行的任务或需要参加的会议；纯通知中仅作告知的时间安排不要列为待办。

严格只返回如下 JSON，不要输出解释或 markdown：
{"intent": "标签", "has_action": true或false,
 "items": [{"task": "事项", "deadline_raw": "原文时间短语或null",
            "deadline_iso": "YYYY-MM-DD或YYYY-MM-DDTHH:MM或null"}]}
没有待办或会议时 items 返回空数组。"""


def week_cn(date_str: str) -> str:
    d = datetime.strptime(date_str, "%Y-%m-%d").date()
    return WEEK_CN[d.weekday()]


def build_user(mail: dict) -> str:
    return (f"接收日期：{mail['recv_date']}（星期{week_cn(mail['recv_date'])}）\n"
            f"发件人：{mail.get('sender', '')}\n"
            f"主题：{mail['subject']}\n正文：{mail['body']}")


def parse_json_lenient(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except Exception:
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            raise
        return json.loads(m.group(0))


def norm_iso(value) -> str | None:
    """把模型输出的日期时间统一为 YYYY-MM-DD 或 YYYY-MM-DDTHH:MM。"""
    if not value or not isinstance(value, str):
        return None
    m = re.search(
        r"(\d{4})\s*[-/年.]\s*(\d{1,2})\s*[-/月.]\s*(\d{1,2})"
        r"(?:[ T]?\s*(\d{1,2})\s*[:：]\s*(\d{2}))?",
        value,
    )
    if not m:
        return None
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if m.group(4) is None:
        return f"{y:04d}-{mo:02d}-{d:02d}"
    return (f"{y:04d}-{mo:02d}-{d:02d}"
            f"T{int(m.group(4)):02d}:{int(m.group(5)):02d}")


def time_match(gold: str | None, pred: str | None) -> bool:
    """日期级语义匹配：金标准仅日期时只比较日期；含时刻则比较到分钟。"""
    g, p = norm_iso(gold), norm_iso(pred)
    if not g or not p:
        return False
    if len(g) == 10:
        return g[:10] == p[:10]
    return g[:16] == p[:16]


def time_match_strict(gold: str | None, pred: str | None) -> bool:
    g, p = norm_iso(gold), norm_iso(pred)
    return bool(g) and g == p


def call_model(messages: list[dict], model: str) -> tuple[dict, float]:
    """返回完整响应 JSON 与耗时；response_format 不被支持时自动降级一次。"""
    url = f"{API_BASE_URL}/chat/completions"
    headers = {"Authorization": f"Bearer {API_KEY}",
               "Content-Type": "application/json"}
    use_json_mode = True
    last_exc = None
    for attempt in range(MAX_RETRIES + 2):
        payload = {"model": model, "messages": messages, "temperature": 0}
        if use_json_mode:
            payload["response_format"] = {"type": "json_object"}
        t0 = time.perf_counter()
        try:
            resp = httpx.post(url, headers=headers, json=payload,
                             timeout=HTTP_TIMEOUT)
            if resp.status_code == 400 and use_json_mode:
                use_json_mode = False  # 部分兼容端点不支持 json_object
                continue
            resp.raise_for_status()
            return resp.json(), time.perf_counter() - t0
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            time.sleep(min(2 ** attempt, 8))
    raise RuntimeError(f"模型调用失败: {last_exc}")


def evaluate(mails: list[dict], records: list[dict]) -> dict:
    n = len(mails)
    intent_ok = 0
    tp = fp = fn = 0
    gold_time_total = 0
    time_correct_order = 0
    time_correct_strict = 0
    time_correct_set = 0
    parse_ok = 0

    for mail, rec in zip(mails, records):
        parsed = rec.get("parsed") or {}
        if rec.get("parse_ok"):
            parse_ok += 1

        gold_intent = mail["intent"]
        pred_intent = parsed.get("intent")
        if pred_intent == gold_intent:
            intent_ok += 1

        gold_has = 1 if mail.get("todos") else 0
        items = parsed.get("items") if isinstance(parsed.get("items"), list) else []
        pred_has = 1 if (items or parsed.get("has_action") is True) else 0
        if gold_has and pred_has:
            tp += 1
        elif pred_has and not gold_has:
            fp += 1
        elif gold_has and not pred_has:
            fn += 1

        gold_times = [t.get("deadline_iso") for t in mail.get("todos", [])]
        pred_times = [norm_iso(it.get("deadline_iso")) if isinstance(it, dict)
                      else None for it in items]
        gold_time_total += len(gold_times)

        # 顺序对齐（与 run_pipeline.py 口径一致：按邮件内条目顺序，缺失计错）
        for i, g in enumerate(gold_times):
            p = pred_times[i] if i < len(pred_times) else None
            if time_match(g, p):
                time_correct_order += 1
            if time_match_strict(g, p):
                time_correct_strict += 1

        # 集合匹配（避免条目顺序差异，多重集贪心）
        remaining = list(pred_times)
        for g in gold_times:
            for j, p in enumerate(remaining):
                if time_match(g, p):
                    time_correct_set += 1
                    remaining.pop(j)
                    break

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0

    lat = [r["latency_sec"] for r in records if r.get("latency_sec") is not None]
    pt = sum(r.get("prompt_tokens", 0) for r in records)
    ct = sum(r.get("completion_tokens", 0) for r in records)

    def p95(xs):
        if not xs:
            return 0.0
        xs = sorted(xs)
        idx = min(len(xs) - 1, int(round(0.95 * (len(xs) - 1))))
        return xs[idx]

    return {
        "n_mails": n,
        "model": records[0]["model"] if records else MODEL_NAME,
        "intent_accuracy": round(intent_ok / n, 4),
        "todo_precision": round(precision, 4),
        "todo_recall": round(recall, 4),
        "todo_f1": round(f1, 4),
        "time_accuracy": round(time_correct_order / gold_time_total, 4)
        if gold_time_total else None,
        "time_accuracy_strict": round(time_correct_strict / gold_time_total, 4)
        if gold_time_total else None,
        "time_set_accuracy": round(time_correct_set / gold_time_total, 4)
        if gold_time_total else None,
        "time_points": gold_time_total,
        "parse_success_rate": round(parse_ok / n, 4),
        "latency_mean_sec": round(statistics.mean(lat), 3) if lat else None,
        "latency_median_sec": round(statistics.median(lat), 3) if lat else None,
        "latency_p95_sec": round(p95(lat), 3) if lat else None,
        "prompt_tokens": pt,
        "completion_tokens": ct,
        "total_tokens": pt + ct,
        "cost_note": "未获取该代理模型单价，不估算金额；以实际账单为准。",
        "mode": "single-shot, no tools, no RAG, no state machine; "
                "time inferred by the model",
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--ids", type=str, default="")
    ap.add_argument("--model", type=str, default=MODEL_NAME)
    args = ap.parse_args()

    if not API_KEY or not API_BASE_URL:
        raise SystemExit("未在 code/.env 配置 API_BASE_URL / API_KEY")

    mails = json.loads(DATA.read_text(encoding="utf-8"))
    if args.ids.strip():
        wanted = {int(x) for x in args.ids.split(",") if x.strip()}
        mails = [m for m in mails if m["id"] in wanted]
    elif args.limit:
        mails = mails[:args.limit]

    print(f"模型={args.model}  待处理 {len(mails)} 封")
    records = []
    for idx, mail in enumerate(mails, 1):
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user(mail)},
        ]
        rec = {"id": mail["id"], "model": args.model}
        try:
            data, latency = call_model(messages, args.model)
            content = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {}) or {}
            rec.update({
                "latency_sec": round(latency, 3),
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
                "raw_content": content,
            })
            try:
                parsed = parse_json_lenient(content)
                rec["parsed"] = parsed
                rec["parse_ok"] = True
            except Exception as pe:  # noqa: BLE001
                rec.update({"parsed": None, "parse_ok": False,
                            "error": f"JSON解析失败: {pe}"})
        except Exception as e:  # noqa: BLE001
            rec.update({"parsed": None, "parse_ok": False,
                        "latency_sec": None, "error": str(e)})
        records.append(rec)

        # 逐封落盘，防止长任务中断丢结果
        PRED_OUT.write_text(
            json.dumps({"benchmark_date": "2026-11-05",
                         "model": args.model,
                         "generated_at": datetime.now().isoformat(
                             timespec="seconds"),
                         "records": records}, ensure_ascii=False, indent=2),
            encoding="utf-8")

        p = rec.get("parsed") or {}
        print(f"[{idx}/{len(mails)}] id={mail['id']} "
              f"gold={mail['intent']} pred={p.get('intent')} "
              f"items={len(p.get('items', []) or [])} "
              f"{rec.get('latency_sec')}s "
              f"{'OK' if rec.get('parse_ok') else rec.get('error', '')}")

    summary = evaluate(mails, records)
    SUM_OUT.parent.mkdir(parents=True, exist_ok=True)
    SUM_OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                       encoding="utf-8")
    print("\n汇总：")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"\n明细: {PRED_OUT}")
    print(f"汇总: {SUM_OUT}")


if __name__ == "__main__":
    main()
