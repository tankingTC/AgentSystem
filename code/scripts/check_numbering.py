# -*- coding: utf-8 -*-
from docx import Document
from docx.oxml.ns import qn

doc = Document(r"D:\code\BiShe\导师要求报告\2027届软件工程专业开题报告（已填写）.docx")
keys = ["一、", "研究内容", "预期达到", "研究方案", "需求分析", "系统功能需求",
        "系统可用性需求", "方案设计", "系统总体设计", "数据库设计", "四、", "五、", "六、",
        "（1）主要", "（3）技术关键"]
for p in doc.paragraphs:
    t = p.text.strip()
    if any(k in t for k in keys) and len(t) < 40:
        numpr = p._p.find(qn('w:pPr') + '/' + qn('w:numPr'))
        numinfo = "自动编号" if numpr is not None else "无编号"
        print(f"[{numinfo}] {t}")
