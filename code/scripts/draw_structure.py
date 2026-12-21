# -*- coding: utf-8 -*-
"""绘制系统功能结构图（黑白线框树状，比例对齐原模板 image2），并替换开题 docx 中的示例图。"""
import os, zipfile, shutil
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

OUT_PNG = r"D:\code\BiShe\AgentSystem\code\scripts\_media\structure.png"
DOCX = r"D:\code\BiShe\导师要求报告\2027届软件工程专业开题报告（已填写）.docx"

# (一级模块, [子功能])
MODULES = [
    ("邮件接入模块", ["邮件导入与解析", "意图智能分类", "摘要生成", "邮件详情查看"]),
    ("智能体处理模块", ["待办与时间抽取", "ReAct 多轮编排", "反思与参数纠错", "置信度路由降级"]),
    ("任务日程模块", ["待办任务管理", "日程与提醒管理", "去重与冲突检测", "截止时间归一化"]),
    ("回复与记忆模块", ["智能回复草拟", "回复流程日志", "RAG 混合检索", "分层记忆沉淀"]),
    ("安全与确认模块", ["写操作人工确认", "注入检测与脱敏", "限流与登录认证", "执行审计追溯"]),
    ("系统管理模块", ["执行日志查询", "Token 成本看板", "模型与参数设置", "数据库版本迁移"]),
]

fig, ax = plt.subplots(figsize=(11.64, 7.05), dpi=200)
ax.set_xlim(0, 100); ax.set_ylim(38, 100); ax.axis("off")

def box(cx, cy, w, h, text, fc, fs, bold=False):
    p = FancyBboxPatch((cx - w/2, cy - h/2), w, h,
                       boxstyle="round,pad=0.02,rounding_size=0.6",
                       linewidth=1.1, edgecolor="black", facecolor=fc)
    ax.add_patch(p)
    ax.text(cx, cy, text, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", color="black", linespacing=1.25)

def line(x1, y1, x2, y2):
    ax.plot([x1, x2], [y1, y2], color="black", linewidth=1.0, zorder=0)

# 顶层
top_y, top_w, top_h = 95.0, 40, 6.2
box(50, top_y, top_w, top_h, "基于 Agent 的邮件智能处理与待办任务管理系统", "#DCE6F1", 12.5, True)

n = len(MODULES)
col_w = 100 / n
m_y, m_w, m_h = 82.5, 14.6, 5.6
bus_y = 88.6
# 顶层到总线
line(50, top_y - top_h/2, 50, bus_y)
line(col_w/2, bus_y, 100 - col_w/2, bus_y)

child_w, child_h = 15.0, 5.4
child_ys = [72.5, 64.0, 55.5, 47.0]

for i, (mod, children) in enumerate(MODULES):
    cx = col_w * (i + 0.5)
    # 总线到模块
    line(cx, bus_y, cx, m_y + m_h/2)
    box(cx, m_y, m_w, m_h, mod, "#EAF0F7", 10, True)
    # 模块到第一个子框
    line(cx, m_y - m_h/2, cx, child_ys[0] + child_h/2)
    for j, c in enumerate(children):
        cy = child_ys[j]
        box(cx, cy, child_w, child_h, c, "white", 8.8)
        if j < len(children) - 1:
            line(cx, cy - child_h/2, cx, child_ys[j+1] + child_h/2)

plt.subplots_adjust(left=0.005, right=0.995, top=0.995, bottom=0.005)
fig.savefig(OUT_PNG, dpi=200, facecolor="white")
plt.close(fig)
print("结构图已生成:", OUT_PNG, os.path.getsize(OUT_PNG), "字节")

# 替换 docx 内的 image2.png（image1 为校徽，保留）
tmp = DOCX + ".tmp"
with zipfile.ZipFile(DOCX, "r") as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
    replaced = False
    for item in zin.infolist():
        data = zin.read(item.filename)
        if item.filename == "word/media/image2.png":
            with open(OUT_PNG, "rb") as f:
                data = f.read()
            replaced = True
        zout.writestr(item, data)
if not replaced:
    raise RuntimeError("未找到 word/media/image2.png")
shutil.move(tmp, DOCX)
print("已替换 docx 内 image2.png ->", DOCX)
