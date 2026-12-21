# -*- coding: utf-8 -*-
"""导出 docx 模板结构：段落 + 表格单元格，带样式名，便于按格式填写。"""
import sys
from docx import Document

path = sys.argv[1]
doc = Document(path)

print("=" * 80)
print("文件:", path)
print("=" * 80)

# 按文档 body 顺序遍历段落与表格
from docx.oxml.ns import qn

body = doc.element.body
p_idx = 0
t_idx = 0
paras = doc.paragraphs
tables = doc.tables

for child in body.iterchildren():
    if child.tag == qn('w:p'):
        p = paras[p_idx]; p_idx += 1
        txt = p.text
        style = p.style.name if p.style else ""
        if txt.strip() or "Heading" in style or "标题" in style:
            print(f"[P|{style}] {txt}")
    elif child.tag == qn('w:tbl'):
        tbl = tables[t_idx]; t_idx += 1
        print(f"\n---- 表格 {t_idx}：{len(tbl.rows)} 行 x {len(tbl.columns)} 列 ----")
        for ri, row in enumerate(tbl.rows):
            cells = []
            seen = set()
            for c in row.cells:
                if id(c._tc) in seen:
                    cells.append("<合并>")
                else:
                    seen.add(id(c._tc))
                    cells.append(c.text.replace("\n", "\\n"))
            print(f"  R{ri}: {cells}")
        print("---- 表格结束 ----\n")
