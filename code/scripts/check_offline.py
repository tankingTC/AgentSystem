"""离线引擎对金标准的快速验证（开发辅助）。"""
from ingestion.mock_adapter import MockMailAdapter
from intelligence.classifier import classify_intent
from intelligence.extractor import extract_todos
from intelligence.time_resolver import resolve_time


def main() -> None:
    adapter = MockMailAdapter()
    emails = adapter.fetch_all()
    gold_map = adapter.fetch_gold()

    intent_ok = 0
    todo_exist_ok = 0
    time_ok = 0
    time_total = 0
    errors = []

    for email in emails:
        gold = gold_map[email.id]
        pred_intent, _ = classify_intent(email)
        if pred_intent == gold["intent"]:
            intent_ok += 1
        else:
            errors.append(f"[分类] id={email.id} 预测={pred_intent} 金标准={gold['intent']}")

        pred_items = extract_todos(email)
        gold_has_todo = 1 if gold["todos"] else 0
        pred_has_todo = 1 if pred_items else 0
        if pred_has_todo == gold_has_todo:
            todo_exist_ok += 1
        else:
            errors.append(f"[待办存在] id={email.id} 预测={pred_has_todo} 金标准={gold_has_todo}")

        for gt in gold["todos"]:
            time_total += 1
            iso = resolve_time(gt["deadline_raw"], email.recv_date)
            if iso == gt["deadline_iso"]:
                time_ok += 1
            else:
                errors.append(
                    f"[时间] id={email.id} raw={gt['deadline_raw']} "
                    f"预测={iso} 金标准={gt['deadline_iso']}"
                )

    n = len(emails)
    print(f"意图分类准确率: {intent_ok}/{n} = {intent_ok/n:.4f}")
    print(f"待办存在性准确率: {todo_exist_ok}/{n} = {todo_exist_ok/n:.4f}")
    print(f"时间解析准确率: {time_ok}/{time_total} = {time_ok/time_total:.4f}")
    if errors:
        print("\n错误明细：")
        for e in errors:
            print(" ", e)


if __name__ == "__main__":
    main()
