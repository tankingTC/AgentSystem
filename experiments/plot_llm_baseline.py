# -*- coding: utf-8 -*-
"""绘制图6-6：关键词规则 / 普通大模型直答 / 智能体方案（离线引擎）三组对比。

数据来源：
  figures/real/real_results.json          （规则基线、智能体离线结果）
  figures/real/llm_baseline_results.json  （普通大模型单轮直答）
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams["font.sans-serif"] = ["SimHei"]
plt.rcParams["axes.unicode_minus"] = False

BASE = os.path.dirname(os.path.abspath(__file__))
REAL = json.load(open(os.path.join(BASE, "figures", "real", "real_results.json"),
                      encoding="utf-8"))
LLM = json.load(open(os.path.join(BASE, "figures", "real",
                                 "llm_baseline_results.json"), encoding="utf-8"))

metrics = ["意图分类准确率", "待办识别 F1", "时间解析准确率"]
rule = [REAL["baseline"]["intent_accuracy"],
        REAL["baseline"]["todo_f1"],
        REAL["baseline"]["time_accuracy"]]
llm = [LLM["intent_accuracy"], LLM["todo_f1"], LLM["time_accuracy"]]
agent = [REAL["agent"]["intent_accuracy"],
         REAL["agent"]["todo_f1"],
         REAL["agent"]["time_accuracy"]]

x = np.arange(len(metrics))
w = 0.26
fig, ax = plt.subplots(figsize=(7.6, 5.2))
b1 = ax.bar(x - w, rule, w, label="关键词规则基线", color="#9ec3e6")
b2 = ax.bar(x, llm, w, label="普通大模型直答", color="#f0b35e")
b3 = ax.bar(x + w, agent, w, label="智能体方案（离线引擎）", color="#2f6db3")

for bars in (b1, b2, b3):
    for r in bars:
        ax.annotate(f"{r.get_height():.3f}",
                    (r.get_x() + r.get_width() / 2, r.get_height()),
                    xytext=(0, 3), textcoords="offset points",
                    ha="center", va="bottom", fontsize=8)

ax.set_xticks(x)
ax.set_xticklabels(metrics)
ax.set_ylim(0, 1.10)
ax.set_ylabel("分数")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.10),
          ncol=3, fontsize=9, frameon=False)
ax.set_title("图6-6 三类方法核心指标对比（32 封标注邮件）", fontsize=11, pad=10)
fig.tight_layout()

out = os.path.join(BASE, "figures", "real", "fig6_6_three_way.png")
fig.savefig(out, dpi=300)
print("saved:", out)
print("rule :", rule)
print("llm  :", llm)
print("agent:", agent)
