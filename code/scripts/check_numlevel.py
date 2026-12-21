# -*- coding: utf-8 -*-
from docx import Document
from docx.oxml.ns import qn

doc = Document(r"D:\code\BiShe\导师要求报告\2027届软件工程专业开题报告（已填写）.docx")
watch = ["研究内容","主要内容","预期达到","技术关键","拟解决","创新","研究方案","需求分析",
         "系统功能需求","系统可用性需求","方案设计","系统总体设计","数据库设计",
         "选题的目的","主要参考文献","工作进度","指导教师"]
for p in doc.paragraphs:
    t = p.text.strip()
    if not t or len(t) > 30:
        continue
    if any(k in t for k in watch):
        pPr = p._p.find(qn('w:pPr'))
        numId = ilvl = None
        if pPr is not None:
            numPr = pPr.find(qn('w:numPr'))
            if numPr is not None:
                nid = numPr.find(qn('w:numId'))
                il = numPr.find(qn('w:ilvl'))
                numId = nid.get(qn('w:val')) if nid is not None else None
                ilvl = il.get(qn('w:val')) if il is not None else None
        print(f"style={p.style.name!r:14} numId={numId} ilvl={ilvl} | {t}")
