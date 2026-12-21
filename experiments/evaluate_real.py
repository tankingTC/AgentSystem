# -*- coding: utf-8 -*-
"""基于真实系统输出的评估与绘图（替代 MOCK）。

输入：experiments/real_predictions.json（由 code/scripts/run_pipeline.py 生成）
输出：experiments/figures/real/ 下的真实指标图表与 real_results.json
所有数值由系统真实运行产生，无随机数；人工耗时未实测，故图5仅对比
基线与智能体的真实处理耗时。
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
from sklearn.metrics import (accuracy_score, confusion_matrix,
                             precision_recall_fscore_support)

plt.rcParams["font.sans-serif"] = ["SimHei"]
plt.rcParams["axes.unicode_minus"] = False
sns.set_style("whitegrid", {"font.sans-serif": ["SimHei"]})

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "..", "data", "test_emails.json")
PRED = os.path.join(BASE, "real_predictions.json")
OUT = os.path.join(BASE, "figures", "real")
os.makedirs(OUT, exist_ok=True)
LABELS = ["general", "notice", "todo", "meeting"]

mails = json.load(open(DATA, encoding="utf-8"))
y_true = [m["intent"] for m in mails]
has_todo_true = [1 if m["todos"] else 0 for m in mails]
pred_data = json.load(open(PRED, encoding="utf-8"))


def prf(ytrue, ypred):
    return precision_recall_fscore_support(
        ytrue, ypred, average="binary", zero_division=0)[:3]


results = {}
for name in ("baseline", "agent"):
    grp = pred_data[name]
    acc = accuracy_score(y_true, grp["y_pred"])
    p, r, f = prf(has_todo_true, grp["todo_pred"])
    time_gold = grp["time_gold"]
    time_pred = grp["time_pred"]
    time_acc = sum(1 for a, b in zip(time_gold, time_pred) if a == b) / len(time_gold)
    results[name] = {
        "intent_accuracy": round(acc, 4),
        "todo_precision": round(p, 4), "todo_recall": round(r, 4),
        "todo_f1": round(f, 4), "time_accuracy": round(time_acc, 4),
        "tool_call_success": grp["tool_call_success"],
        "cost_mean_sec": grp["cost_mean_sec"],
        "y_pred": grp["y_pred"], "todo_pred": grp["todo_pred"],
    }

# 图1 混淆矩阵（agent）
cm = confusion_matrix(y_true, results["agent"]["y_pred"], labels=LABELS)
plt.figure(figsize=(6.5, 5.2))
sns.heatmap(cm, annot=True, fmt="d", cmap="Blues",
            xticklabels=LABELS, yticklabels=LABELS)
plt.xlabel("预测意图"); plt.ylabel("真实意图")
plt.title("图6-1 意图分类混淆矩阵（真实系统结果）", fontsize=11)
plt.tight_layout(); plt.savefig(os.path.join(OUT, "fig6_1_confusion.png"), dpi=300); plt.close()

# 图2 待办 P/R/F1
x = np.arange(3); w = 0.35
plt.figure(figsize=(7, 4.8))
bv = [results["baseline"]["todo_" + m] for m in ("precision", "recall", "f1")]
av = [results["agent"]["todo_" + m] for m in ("precision", "recall", "f1")]
plt.bar(x - w/2, bv, w, label="关键词规则基线", color="#9ec3e6")
plt.bar(x + w/2, av, w, label="智能体方案", color="#2f6db3")
plt.xticks(x, ["精确率", "召回率", "F1"]); plt.ylim(0, 1.05)
plt.ylabel("分数"); plt.legend()
plt.title("图6-2 待办抽取 P/R/F1 对比（真实系统结果）", fontsize=11)
plt.tight_layout(); plt.savefig(os.path.join(OUT, "fig6_2_todo_prf.png"), dpi=300); plt.close()

# 图3 时间解析
plt.figure(figsize=(6, 4.5))
plt.bar(["关键词规则基线", "智能体方案"],
        [results["baseline"]["time_accuracy"], results["agent"]["time_accuracy"]],
        color=["#9ec3e6", "#2f6db3"])
plt.ylabel("时间解析准确率"); plt.ylim(0, 1.05)
plt.title("图6-3 时间信息解析准确率（真实系统结果）", fontsize=11)
plt.tight_layout(); plt.savefig(os.path.join(OUT, "fig6_3_time.png"), dpi=300); plt.close()

# 图4 工具调用成功率
plt.figure(figsize=(6, 4.5))
plt.bar(["智能体工具调用"], [results["agent"]["tool_call_success"]], color="#2f6db3")
plt.ylabel("成功率"); plt.ylim(0, 1.05)
plt.title("图6-4 工具调用成功率（真实系统结果）", fontsize=11)
plt.tight_layout(); plt.savefig(os.path.join(OUT, "fig6_4_toolcall.png"), dpi=300); plt.close()

# 图5 真实处理耗时（无人工实测，仅基线/智能体）
plt.figure(figsize=(7, 4.6))
plt.bar(["关键词规则基线", "智能体方案"],
        [results["baseline"]["cost_mean_sec"], results["agent"]["cost_mean_sec"]],
        color=["#9ec3e6", "#2f6db3"])
plt.ylabel("平均每封处理耗时/秒")
plt.title("图6-5 单封邮件平均处理耗时（真实测量；离线规则引擎）", fontsize=11)
plt.tight_layout(); plt.savefig(os.path.join(OUT, "fig6_5_cost.png"), dpi=300); plt.close()

json.dump(results, open(os.path.join(OUT, "real_results.json"), "w",
                        encoding="utf-8"), ensure_ascii=False, indent=2)

print("真实结果汇总：")
for name in ("baseline", "agent"):
    r = results[name]
    print(f"[{name}] 意图准确率={r['intent_accuracy']} "
          f"P={r['todo_precision']} R={r['todo_recall']} F1={r['todo_f1']} "
          f"时间={r['time_accuracy']} 工具={r['tool_call_success']} "
          f"耗时={r['cost_mean_sec']}s")
print("图表目录:", OUT)
