# -*- coding: utf-8 -*-
"""生成毕业设计说明书第1-4章设计示意图（黑白/浅蓝线框风格）。"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Ellipse

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

OUT = r"D:\code\BiShe\03_论文与答辩\figures"
os.makedirs(OUT, exist_ok=True)

BLUE = "#DCE6F1"; BLUE2 = "#EAF0F7"; GREY = "#F2F2F2"

def new_ax(w=11, h=6.2, xlim=(0, 100), ylim=(0, 100)):
    fig, ax = plt.subplots(figsize=(w, h), dpi=200)
    ax.set_xlim(*xlim); ax.set_ylim(*ylim); ax.axis("off")
    return fig, ax

def box(ax, cx, cy, w, h, text, fc="white", fs=9.5, bold=False, rounded=0.8):
    p = FancyBboxPatch((cx-w/2, cy-h/2), w, h,
                       boxstyle=f"round,pad=0.02,rounding_size={rounded}",
                       lw=1.1, edgecolor="#222", facecolor=fc)
    ax.add_patch(p)
    ax.text(cx, cy, text, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", linespacing=1.3)
    return (cx, cy, w, h)

def ellipse(ax, cx, cy, w, h, text, fc="white", fs=9):
    e = Ellipse((cx, cy), w, h, lw=1.0, edgecolor="#222", facecolor=fc)
    ax.add_patch(e)
    ax.text(cx, cy, text, ha="center", va="center", fontsize=fs, linespacing=1.25)

def arrow(ax, p1, p2, text="", color="#333", ls="-", fs=8.5, rad=0.0):
    x1, y1 = p1; x2, y2 = p2
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="-|>", color=color, lw=1.1,
                                linestyle=ls,
                                connectionstyle=f"arc3,rad={rad}"))
    if text:
        ax.text((x1+x2)/2, (y1+y2)/2 + 1.6, text, ha="center", va="bottom",
                fontsize=fs, color=color)

def bottom(b): x,y,w,h=b; return (x, y-h/2)
def top(b): x,y,w,h=b; return (x, y+h/2)
def left(b): x,y,w,h=b; return (x-w/2, y)
def right(b): x,y,w,h=b; return (x+w/2, y)

def save(fig, name):
    fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01)
    path = os.path.join(OUT, name)
    fig.savefig(path, dpi=200, facecolor="white")
    plt.close(fig)
    print("saved", name)

# ---------- 图1-1 技术路线 ----------
fig, ax = new_ax(11, 3.4, ylim=(0, 100))
steps = [("文献调研与\n需求分析", BLUE), ("邮件数据集\n构建与标注", BLUE2),
         ("总体架构与\n数据库设计", BLUE), ("ReAct智能体\n与工具实现", BLUE2),
         ("工作台、安全\n与记忆模块", BLUE), ("测试实验、消融\n与论文撰写", BLUE2)]
w, h, gap = 14.5, 34, 2.2
x = 2 + w/2
prev = None
for txt, fc in steps:
    b = box(ax, x, 52, w, h, txt, fc=fc, fs=9, bold=True)
    if prev:
        arrow(ax, right(prev), left(b))
    prev = b
    x += w + gap
save(fig, "fig1_1_route.png")

# ---------- 图2-1 ReAct 循环 ----------
fig, ax = new_ax(9.5, 5.6, xlim=(0,100), ylim=(8,96))
c = (50, 52)
b1 = box(ax, 50, 84, 22, 10, "推理规划 Plan", BLUE, 10, True)
b2 = box(ax, 82, 52, 22, 10, "工具行动 Act", BLUE2, 10, True)
b3 = box(ax, 50, 20, 22, 10, "观察结果 Observe", BLUE, 10, True)
b4 = box(ax, 18, 52, 22, 10, "反思纠错 Reflect", BLUE2, 10, True)
arrow(ax, bottom(b1), top(b2), rad=-0.25)
arrow(ax, (71,47), (58,25), rad=-0.25)
arrow(ax, (39,25), (29,47), rad=-0.25)
arrow(ax, (29,57), (40,79), rad=-0.25)
box(ax, 50, 52, 20, 9, "多轮 ReAct\n状态机", "#F7F7F7", 9.5, True)
conf = box(ax, 82, 24, 24, 11, "写操作：人工确认\n批准后执行 / 拒绝取消", "#FBE9E7", 8.8)
arrow(ax, bottom(b2), top(conf), text="写工具")
save(fig, "fig2_1_react.png")

# ---------- 图2-2 RAG 流程 ----------
fig, ax = new_ax(11, 4.6, ylim=(10,92))
a = box(ax, 12, 66, 18, 12, "历史邮件与\n处理记录", BLUE, 9)
b = box(ax, 33, 66, 16, 12, "分块 / 摘要\n与嵌入", BLUE2, 9)
c1 = box(ax, 55, 78, 20, 9, "关键词召回 0.45", "white", 9)
c2 = box(ax, 55, 58, 20, 9, "向量召回 0.55", "white", 9)
d = box(ax, 76, 68, 18, 12, "查询改写·融合\n重排·Top-K", BLUE, 9)
e = box(ax, 92-2, 68, 14, 12, "拼入提示\n生成回复", BLUE2, 9)
arrow(ax, right(a), left(b)); arrow(ax, right(b), left(c1)); arrow(ax, right(b), left(c2))
arrow(ax, right(c1), (67,71)); arrow(ax, right(c2), (67,65))
arrow(ax, right(d), left(e))
m1 = box(ax, 25, 26, 22, 10, "工作记忆 working", GREY, 9)
m2 = box(ax, 51, 26, 22, 10, "情景记忆 episodic", GREY, 9)
m3 = box(ax, 77, 26, 22, 10, "长期记忆 longterm", GREY, 9)
ax.text(50, 40, "三层记忆与摘要沉淀（consolidate）", ha="center", fontsize=9, color="#444")
arrow(ax, top(m2), (40,60), ls="--", color="#777")
save(fig, "fig2_2_rag.png")

# ---------- 图3-1 用例图 ----------
fig, ax = new_ax(9.5, 6.4, xlim=(0,100), ylim=(5,95))
# actor
ax.plot([10,10],[52,64], color="#222", lw=1.4)
ax.add_patch(plt.Circle((10,68), 3.2, fill=False, lw=1.4, color="#222"))
ax.plot([4,16],[60,60], color="#222", lw=1.4)
ax.plot([10,5],[52,44]); ax.plot([10,15],[52,44])
ax.text(10,38,"个人用户", ha="center", fontsize=10, fontweight="bold")
cases = ["导入与解析邮件","查看分类与摘要","管理待办与日程","智能回复草拟",
         "确认写操作","查看执行日志与成本","模型/安全/回复设置"]
ys = [84,72,60,48,36,24,12]
for txt, y in zip(cases, ys):
    ellipse(ax, 52, y, 30, 8.2, txt, BLUE2 if "确认" in txt else "white", 9)
    ax.plot([14,37],[60 if False else y, y], color="#555", lw=0.8)
ellipse(ax, 86, 36, 22, 8, "批准 / 拒绝", "#FBE9E7", 8.5)
ax.plot([67,75],[36,36], color="#555", lw=0.8)
save(fig, "fig3_1_usecase.png")

# ---------- 图3-2 数据流图 ----------
fig, ax = new_ax(11, 5.8, ylim=(8,94))
src = box(ax, 10, 78, 15, 10, "邮件源\n(Mock/IMAP)", BLUE, 9)
parse = box(ax, 29, 78, 15, 10, "接入解析", BLUE2, 9)
db = box(ax, 47, 78, 14, 10, "邮件库", GREY, 9)
ai = box(ax, 66, 78, 18, 10, "分类/摘要/抽取\n时间归一化", BLUE, 9)
sm = box(ax, 87, 78, 18, 10, "ReAct 状态机\n规划与工具选择", BLUE2, 9)
for a,b in [(src,parse),(parse,db),(db,ai),(ai,sm)]:
    arrow(ax, right(a), left(b))
ro = box(ax, 74, 50, 20, 10, "只读工具：检索/查询\n直接执行", "white", 9)
wr = box(ax, 40, 50, 22, 10, "写工具：建待办/日程\n草拟/发送", "#FBE9E7", 9)
cf = box(ax, 15, 50, 20, 10, "确认中心\n用户批准/拒绝", "#FBE9E7", 9)
arrow(ax, bottom(sm), top(ro), rad=0.1)
arrow(ax, bottom(sm), top(wr), rad=-0.1)
arrow(ax, left(wr), right(cf), text="拦截")
execb = box(ax, 40, 24, 24, 10, "执行并写入任务/日历/草稿", BLUE, 9)
logb = box(ax, 74, 24, 20, 10, "执行日志 / 记忆\n成本记录", GREY, 9)
ui = box(ax, 15, 24, 20, 10, "Web 工作台展示", BLUE2, 9)
arrow(ax, bottom(cf), (20,29)); arrow(ax, (25,45), (34,29), rad=-0.2)
arrow(ax, bottom(wr), top(execb))
arrow(ax, right(execb), left(logb))
arrow(ax, left(execb), right(ui), rad=0.1)
save(fig, "fig3_2_dfd.png")

# ---------- 图4-1 五层架构 ----------
fig, ax = new_ax(10.5, 6.4, xlim=(0,100), ylim=(8,96))
layers = [
    ("交互展示层", "邮件卡片/详情 · 待办 · 日历 · 确认中心 · 日志 · 看板 · 设置 · SSE流式", BLUE),
    ("智能体编排层", "多轮 ReAct 状态机：Plan-Act-Observe-Reflect · 置信路由 · 纠错与熔断", BLUE2),
    ("智能处理层", "提示词中心 · 输出校验守卫 · LLM客户端 · 离线规则引擎 · 时间解析", BLUE),
    ("工具与记忆层", "7个工具 · 参数约束/去重/冲突检测 · 混合检索记忆 · 成本计量", BLUE2),
    ("数据接入与存储层", "Mock/IMAP适配器 · SQLite(迁移/索引) · 邮件/待办/日程/日志等9表", BLUE),
]
y = 84
for name, comp, fc in layers:
    box(ax, 40, y, 66, 12.5, f"{name}\n{comp}", fc, 8.8, bold=False)
    y -= 16
side = box(ax, 86, 44, 20, 72, "横切：认证登录\n提示注入检测\n敏感信息脱敏\n接口限流\n人工确认\n审计日志", "#FBE9E7", 9)
save(fig, "fig4_1_arch.png")

# ---------- 图4-3 状态机 ----------
fig, ax = new_ax(11, 6.2, ylim=(6,96))
r = box(ax, 12, 84, 16, 9, "接收/解析", BLUE, 9)
cls = box(ax, 32, 84, 18, 9, "分类·摘要·抽取", BLUE2, 9)
conf = box(ax, 53, 84, 18, 9, "置信度判断", BLUE, 9)
plan = box(ax, 74, 84, 16, 9, "Plan 规划", BLUE2, 9)
act = box(ax, 90-2, 60, 15, 9, "Act 调用工具", BLUE, 9)
obs = box(ax, 70, 40, 17, 9, "Observe 观察", BLUE2, 9)
ref = box(ax, 47, 40, 17, 9, "Reflect 反思", BLUE, 9)
arrow(ax, right(r), left(cls)); arrow(ax, right(cls), left(conf)); arrow(ax, right(conf), left(plan))
arrow(ax, (78,79.5), (87,65))
low = box(ax, 27, 63, 18, 8, "低置信：复核/离线兜底", GREY, 8.3)
arrow(ax, (47,80), (31,67), ls="--", color="#777")
write = box(ax, 90-2, 38, 15, 9, "写操作确认?", "#FBE9E7", 8.8)
arrow(ax, bottom(act), top(write))
cf = box(ax, 88, 20, 18, 9, "确认中心 批准/拒绝", "#FBE9E7", 8.8)
arrow(ax, bottom(write), top(cf), text="是")
arrow(ax, (82,35.5), (74,42), text="否/只读")
arrow(ax, (80,20), (76,35.5), rad=0.2)
arrow(ax, left(obs), right(ref))
arrow(ax, (55,44.5), (68,79.5), rad=-0.25, text="未完成继续")
end = box(ax, 24, 40, 18, 9, "结构化落库/结束", BLUE2, 9)
arrow(ax, left(ref), right(end), text="完成")
err = box(ax, 24, 20, 22, 9, "参数纠错·重试·熔断降级", GREY, 8.6)
arrow(ax, bottom(ref), top(err), ls="--", color="#777")
save(fig, "fig4_3_state.png")

# ---------- 图4-4 ER 关系 ----------
fig, ax = new_ax(10.5, 6.4, xlim=(0,100), ylim=(6,96))
center = box(ax, 50, 50, 20, 12, "emails\n邮件主表", BLUE, 10, True)
children = [
    (16, 84, "todos 待办\nemail_id 1:N"),
    (50, 88, "calendar_events 日程\nemail_id 1:N"),
    (84, 84, "confirm_requests 确认\nemail_id 1:N"),
    (14, 50, "agent_logs 日志\nemail_id 1:N"),
    (86, 50, "memory_chunks 记忆\nemail_id 1:N"),
    (18, 16, "reply_drafts 草稿\nemail_id 1:N"),
    (50, 12, "cost_records 成本\nemail_id 1:N"),
]
for x,y,t in children:
    b = box(ax, x, y, 21, 9.5, t, "white", 8.6)
    # 连线到中心
    dx = 50-x; dy=50-y
    import math
    dist = math.hypot(dx,dy)
    ux,uy = dx/dist, dy/dist
    arrow(ax, (50-ux*10, 50-uy*6), (x+ux*10.5, y+uy*5))
meta = box(ax, 85, 14, 20, 9, "schema_meta\n版本键值（独立）", GREY, 8.6)
save(fig, "fig4_4_er.png")

print("ALL DONE")
