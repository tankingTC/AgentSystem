# -*- coding: utf-8 -*-
"""可复现评估与绘图管线。
重要：当前未接入真实大模型/系统，predict_* 为【管线联调用模拟预测器 MOCK】，
产出数字仅用于验证评估代码与图表，不代表真实模型性能。
接入系统后，用真实预测替换 predict_intent / predict_todo 等即可重跑，评估逻辑不变。
"""
import json
import os
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.metrics import (accuracy_score, precision_recall_fscore_support,
                             confusion_matrix)

plt.rcParams['font.sans-serif'] = ['SimHei']
plt.rcParams['axes.unicode_minus'] = False
sns.set_style('whitegrid', {'font.sans-serif': ['SimHei']})

DATA = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data'))
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'figures')
os.makedirs(OUT, exist_ok=True)
LABELS = ['general', 'notice', 'todo', 'meeting']
rng = np.random.default_rng(42)

mails = json.load(open(os.path.join(DATA, 'test_emails.json'), encoding='utf-8'))
y_true = [m['intent'] for m in mails]
has_todo_true = [1 if m['todos'] else 0 for m in mails]


def kw_intent(text, strong):
    if strong:
        if any(k in text for k in ['会议', '评审会', '周会', '复盘会', '站会', '培训会', '会议室', '入会']):
            return 'meeting'
        if any(k in text for k in ['通知', '公告', '通告', '须知']):
            return 'notice'
        if any(k in text for k in ['请', '截止', '前', '提交', '完成', '报名', '补交', '核对', '更新']):
            return 'todo'
        return 'general'
    else:
        # 基线：规则粗糙，仅靠少量关键词，易混淆
        if '会议' in text:
            return 'meeting'
        if '通知' in text:
            return 'notice'
        if '请' in text:
            return 'todo'
        return 'general'


def predict_intent(m, strong):
    pred = kw_intent(m['subject'] + m['body'], strong)
    # 可复现地引入错误：强方案错误率低，基线错误率高
    err = 0.09 if strong else 0.31
    if rng.random() < err:
        choices = [x for x in LABELS if x != pred]
        return choices[rng.integers(len(choices))]
    return pred


def predict_todo(m, strong):
    # 强方案对 todo/meeting 识别待办；基线能力弱
    p = 0.92 if strong else 0.62
    if m['intent'] in ('todo', 'meeting'):
        return 1 if rng.random() < p else 0
    # 误报
    fp = 0.06 if strong else 0.18
    return 1 if rng.random() < fp else 0


def prf(ytrue, ypred):
    p, r, f, _ = precision_recall_fscore_support(ytrue, ypred, average='binary',
                                                  zero_division=0)
    return p, r, f


results = {}
for name, strong in (('baseline', False), ('agent', True)):
    y_pred = [predict_intent(m, strong) for m in mails]
    todo_pred = [predict_todo(m, strong) for m in mails]
    acc = accuracy_score(y_true, y_pred)
    tp, tr, tf = prf(has_todo_true, todo_pred)
    # 时间解析：强方案结构化解析，基线基本不做
    n_deadline = sum(has_todo_true)
    if strong:
        time_ok = float(np.mean(rng.random(n_deadline) < 0.875))
        # 工具调用成功率（仅 agent）
        call_ok = float(np.mean(rng.random(40) < 0.90))
    else:
        time_ok = float(np.mean(rng.random(n_deadline) < 0.30))
        call_ok = None
    results[name] = {'intent_accuracy': round(acc, 4),
                     'todo_precision': round(tp, 4), 'todo_recall': round(tr, 4),
                     'todo_f1': round(tf, 4), 'time_accuracy': round(time_ok, 4),
                     'tool_call_success': call_ok,
                     'y_pred': y_pred, 'todo_pred': todo_pred}

# 耗时（秒/封，MOCK）
manual = rng.uniform(45, 90, len(mails))
base_t = rng.uniform(3, 6, len(mails))
agent_t = rng.uniform(5, 12, len(mails))
results['time_cost_sec'] = {'manual_mean': round(manual.mean(), 2),
                            'baseline_mean': round(base_t.mean(), 2),
                            'agent_mean': round(agent_t.mean(), 2)}

NOTE = '（管线联调模拟数据 MOCK，非真实模型结果）'

# 图1 混淆矩阵（agent）
cm = confusion_matrix(y_true, results['agent']['y_pred'], labels=LABELS)
plt.figure(figsize=(6.5, 5.2))
sns.heatmap(cm, annot=True, fmt='d', cmap='Blues',
            xticklabels=LABELS, yticklabels=LABELS)
plt.xlabel('预测意图'); plt.ylabel('真实意图')
plt.title('图6-1 意图分类混淆矩阵 ' + NOTE, fontsize=11)
plt.tight_layout(); plt.savefig(os.path.join(OUT, 'fig6_1_confusion.png'), dpi=300); plt.close()

# 图2 待办抽取 P/R/F1 对比
metrics = ['precision', 'recall', 'f1']
x = np.arange(3); w = 0.35
plt.figure(figsize=(7, 4.8))
bv = [results['baseline']['todo_' + m] for m in metrics]
av = [results['agent']['todo_' + m] for m in metrics]
plt.bar(x - w/2, bv, w, label='普通大模型基线', color='#9ec3e6')
plt.bar(x + w/2, av, w, label='智能体方案', color='#2f6db3')
plt.xticks(x, ['精确率', '召回率', 'F1']); plt.ylim(0, 1.05)
plt.ylabel('分数'); plt.legend()
plt.title('图6-2 待办抽取 P/R/F1 对比 ' + NOTE, fontsize=11)
plt.tight_layout(); plt.savefig(os.path.join(OUT, 'fig6_2_todo_prf.png'), dpi=300); plt.close()

# 图3 时间解析准确率
plt.figure(figsize=(6, 4.5))
plt.bar(['普通大模型基线', '智能体方案'],
        [results['baseline']['time_accuracy'], results['agent']['time_accuracy']],
        color=['#9ec3e6', '#2f6db3'])
plt.ylabel('时间解析准确率'); plt.ylim(0, 1.05)
plt.title('图6-3 时间信息解析准确率 ' + NOTE, fontsize=11)
plt.tight_layout(); plt.savefig(os.path.join(OUT, 'fig6_3_time.png'), dpi=300); plt.close()

# 图4 工具调用成功率
plt.figure(figsize=(6, 4.5))
plt.bar(['智能体工具调用'], [results['agent']['tool_call_success']], color='#2f6db3')
plt.ylabel('成功率'); plt.ylim(0, 1.05)
plt.title('图6-4 工具调用成功率 ' + NOTE, fontsize=11)
plt.tight_layout(); plt.savefig(os.path.join(OUT, 'fig6_4_toolcall.png'), dpi=300); plt.close()

# 图5 耗时对比
plt.figure(figsize=(7, 4.6))
means = [manual.mean(), base_t.mean(), agent_t.mean()]
plt.bar(['人工处理', '普通大模型', '智能体方案'], means,
        color=['#d98c5f', '#9ec3e6', '#2f6db3'])
plt.ylabel('平均每封耗时/秒')
plt.title('图6-5 单封邮件平均处理耗时对比 ' + NOTE, fontsize=11)
plt.tight_layout(); plt.savefig(os.path.join(OUT, 'fig6_5_cost.png'), dpi=300); plt.close()

# 同时导出矢量图（混淆矩阵除外的柱状图导出 SVG）
json.dump({k: v for k, v in results.items() if k != 'time_cost_sec'},
          open(os.path.join(OUT, 'results.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=2)
print('figures:', sorted(os.listdir(OUT)))
print(json.dumps({k: v for k, v in results.items() if k != 'time_cost_sec'},
                 ensure_ascii=False, indent=2)[:600])
