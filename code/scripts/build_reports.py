# -*- coding: utf-8 -*-
"""严格按导师模板生成开题报告与任务书：保留样式/表格框架，替换为邮件Agent系统真实内容。"""
import copy
from docx import Document
from docx.text.paragraph import Paragraph
from docx.table import Table
from docx.oxml.ns import qn

OUT_DIR = r"D:\code\BiShe\导师要求报告"
KT_TPL = OUT_DIR + r"\2027届软件工程专业开题报告参考模板.docx"
RW_TPL = OUT_DIR + r"\2027届软件工程专业任务书参考模板.docx"
KT_OUT = OUT_DIR + r"\2027届软件工程专业开题报告（已填写）.docx"
RW_OUT = OUT_DIR + r"\2027届软件工程专业任务书（已填写）.docx"

# ============ 通用工具 ============

def set_text(p, text):
    """保留首个 run 的字符格式，整体替换段落文本。"""
    runs = p.runs
    if runs:
        runs[0].text = text
        for r in runs[1:]:
            r._element.getparent().remove(r._element)
    else:
        p.add_run(text)

def set_cell(cell, text):
    p = cell.paragraphs[0]
    set_text(p, text)
    for extra in cell.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)

def replace_by_prefix(doc, mapping, label):
    hit = [False] * len(mapping)
    for p in doc.paragraphs:
        t = p.text.strip()
        if not t:
            continue
        for i, (pre, new) in enumerate(mapping):
            if not hit[i] and t.startswith(pre):
                set_text(p, new)
                hit[i] = True
                break
    missing = [mapping[i][0][:18] for i in range(len(mapping)) if not hit[i]]
    print(f"[{label}] 共{len(mapping)}段，未命中: {missing}")

def find_para(doc, key, start=0):
    for i, p in enumerate(doc.paragraphs):
        if i >= start and key in p.text:
            return i, p
    raise ValueError("找不到段落: " + key)

def replace_refs(doc, start_key, end_key, refs, label):
    si, _ = find_para(doc, start_key)
    ei = len(doc.paragraphs)
    if end_key:
        for i in range(si + 1, len(doc.paragraphs)):
            if doc.paragraphs[i].text.strip().startswith(end_key):
                ei = i
                break
    targets = [p for p in doc.paragraphs[si + 1:ei] if p.text.strip()]
    print(f"[{label}] 模板文献 {len(targets)} 条，准备写入 {len(refs)} 条")
    # 数量对齐：多则删，少则复制最后一条段落
    while len(targets) > len(refs):
        p = targets.pop()
        p._p.getparent().remove(p._p)
    while len(targets) < len(refs):
        last_p = targets[-1]._p
        new_el = copy.deepcopy(last_p)
        last_p.addnext(new_el)
        np = Paragraph(new_el, targets[-1]._parent)
        targets.append(np)
    for p, ref in zip(targets, refs):
        set_text(p, ref)

# ============ 开题报告正文 ============

KT_MAP = [
("随着我国经济水平提升",
 "随着电子邮件成为高校师生与企业日常沟通、任务传达和会议协调的重要入口，邮箱中的通知公告、待办事项、会议邀请与普通邮件相互混杂，用户需要逐封阅读、人工分类并记录截止时间，处理耗时且容易遗漏任务。传统邮件客户端主要依赖规则过滤与关键词检索，难以理解邮件语义，也无法把邮件中的任务和时间信息转化为可执行的日程与待办。近年来，以大语言模型为核心、具备函数调用与“推理—行动”能力的智能体技术快速发展，为邮件信息的自动理解与任务闭环管理提供了新的技术途径。"),
("本课题旨在设计并开发",
 "本课题设计并实现一个基于 Agent 的邮件智能处理与待办任务管理系统。系统采用 Python 语言与 FastAPI 框架构建后端，以 SQLite 存储邮件、待办、日程与执行日志，通过 OpenAI 兼容接口接入大语言模型，使用自研 ReAct 状态机编排“感知—规划—行动—观察—反思”流程，并基于函数调用封装邮件、任务、日历、记忆等工具，实现邮件接入解析、意图分类、摘要生成、待办与相对时间抽取、日程与提醒创建、智能回复草拟以及写操作人工确认。"),
("选题意义主要体现在",
 "选题意义主要体现在两方面：对用户而言，系统将邮件阅读、任务登记、日程安排与回复草拟整合到统一工作台，减少重复的人工整理与时间换算，降低任务遗漏风险；对智能体应用而言，系统在写操作前引入人工确认、参数校验、待办去重与日程冲突检测，并记录完整的执行轨迹与模型调用成本，为“可控制、可追溯”的个人办公智能体提供可复现的工程实践样本，具有较好的实用价值与参考意义。"),

("本系统围绕普通用户",
 "本系统面向存在大量邮件处理与个人任务管理需求的使用者，围绕“邮件接入—智能理解—任务抽取—工具执行—人工确认—记忆与审计”的完整闭环开展研究。主要内容包括：邮件接入与解析模块，开发阶段采用带人工标注的模拟邮件数据集，并预留 IMAP/SMTP 适配接口；智能处理模块，实现普通沟通、通知、待办、会议四类意图分类、摘要生成以及待办事项、责任人、截止时间的结构化抽取；智能体编排模块，基于函数调用封装创建待办、创建日程、设置提醒、草拟回复、检索记忆等工具，采用多轮 ReAct 循环完成规划、执行、反思与参数纠错；Web 工作台模块，提供卡片式邮件浏览、邮件详情与流式摘要、待办与日程管理、确认中心、执行日志、成本看板和系统设置。"),
("研究重点聚焦于",
 "研究重点在于：一是提升意图分类、待办存在性判断与相对时间解析的准确性；二是保证函数调用参数正确、工具执行稳定，并通过待办相似度去重、日程时间冲突检测和失败自我纠错增强可靠性；三是在自动执行与人工控制之间取得平衡，所有创建、发送等写操作均进入确认队列，执行过程全程留痕。研究难点集中在模糊与相对时间表达（如“下周三下班前”“月底前”）的归一化、多轮上下文与记忆检索的相关性，以及模型输出不稳定时的结构化校验、失败重试与离线降级。"),

("功能完整实现",
 "功能完整实现：完成邮件解析、分类摘要、待办与时间抽取、工具调用、人工确认、日程待办管理、记忆检索、成本统计与系统设置等模块，使“导入邮件—智能处理—确认执行—日志追溯”流程可端到端运行。"),
("用户体验优化",
 "交互体验优化：提供卡片式邮件列表、详情弹窗、流式输出、回复流程时间线与一键确认，界面简洁、操作路径短，智能体的规划、调用与观察过程对用户可见。"),
("数据安全可靠",
 "安全可控：写操作必须经人工批准后执行，具备提示注入检测、敏感信息脱敏、接口限流与可选登录认证，关键操作写入审计日志，可追溯、可回放。"),
("性能稳定高效",
 "性能与可维护性：数据库建立索引并支持版本化迁移，重复待办可去重、日程冲突可检测，常用页面与接口响应迅速；在未配置密钥或模型不可用时自动降级到离线规则引擎，保证演示与测试可复现。"),
("实用性达标",
 "实验可量化：在 32 封人工标注邮件、16 个待办事项上评估意图分类、待办抽取与时间解析指标，并与普通大模型直接问答基线对比，形成可写入毕业设计说明书的实验结果。"),

("前后端分离架构实现",
 "分层架构与函数调用：采用数据接入层、智能处理层、智能体编排层、工具与记忆层、交互展示层的分层设计，通过 OpenAI 兼容的函数调用协议，把大模型的语言理解能力与确定性的任务、日历、邮件工具连接起来。"),
("多角色权限管理",
 "ReAct 多轮状态机：自研状态机实现规划、行动、观察与反思节点，支持子任务分解、低置信度复核、工具报错后的参数修复以及最大步数保护，避免无效循环和重复执行。"),
("模块集成与数据关联",
 "时间解析与数据约束：构建中文相对时间规则解析器，结合基准日期把“本周五”“明天下午三点”等表达转换为标准时间；在写入层实现基于文本相似度的待办去重与日程区间重叠检测，保障数据一致。"),
("数据库设计与优化",
 "混合检索记忆：采用关键词与向量混合召回、查询改写与重排序，并将记忆划分为工作记忆、情景记忆与长期记忆，支持摘要沉淀、类型权重与时间衰减，为多轮处理提供相关上下文。"),
("服务流程的数字化实现",
 "可靠性与可观测性：实现模型熔断与离线降级、Token 用量与成本计量、结构化执行日志、SSE 流式输出以及运行时设置中心，提升系统稳定性、可调试性与可演示性。"),

("交易安全与溯源",
 "邮件语义到结构化任务的转换：解决通知、待办、会议等多类别混杂以及任务隐含、截止时间表述多样导致的抽取困难，通过大模型抽取、输出结构校验、规则兜底与人工标注集评测共同保证质量。"),
("双角色权限协同",
 "相对时间归一化与数据一致性：处理跨星期、节假日以及“下班前”等模糊时点，同时避免重复创建待办和日程时间冲突，保证任务与日历数据准确、可核对。"),
("领养流程规范化",
 "智能体写操作的安全可控：应对模型误判或邮件中提示注入可能引发的误创建、误发送风险，通过工具白名单、最小参数校验、写操作人工确认、注入检测与完整审计日志加以控制。"),

("多角色协同架构设计",
 "闭环式任务执行：系统不止于邮件摘要与文本生成，而是把抽取结果通过工具调用落到待办、日程、提醒与回复草稿，形成“理解—决策—执行—反馈”的完整处理闭环。"),
("全流程线上化服务闭环",
 "可控的纠错与确认机制：引入反思节点、参数自我修复、置信度路由与写操作人工确认，在提升自动化程度的同时控制误操作风险，且每一步推理与调用均可查看、可追溯。"),
("数据驱动的服务优化",
 "混合记忆与可量化评测：实现关键词—向量混合检索与分层记忆沉淀，并在自建标注数据集上与普通问答基线对比，结合工具调用成功率、时间解析率与调用成本进行多维度评估。"),

("系统功能需求将围绕",
 "系统主要服务于需要处理大量办公邮件的个人用户。用户无需手工维护复杂过滤规则，即可导入或接入邮件，查看自动分类、摘要以及抽取出的待办事项与截止时间，在工作台中集中管理任务、日程和回复草稿；对于创建待办、写入日程、发送邮件等写操作，系统不直接执行，而是生成确认请求，由用户在确认中心核对工具名称与参数后批准或拒绝，并可在执行日志中查看完整的规划、工具调用、观察与反思记录。系统还提供记忆检索、成本看板以及模型、安全策略与回复风格等运行参数设置。考虑到课题定位为个人办公助手，系统不设置多商户与复杂角色体系，而以“操作前确认、操作后审计”实现关键行为的可控与可追溯；登录认证、访问限流与信息脱敏均可通过配置开启，以适应本机演示与局域网部署等不同场景。"),
("系统可用性需求方面",
 "在可用性方面，界面遵循简洁直观原则，采用卡片式邮件列表、详情弹窗与状态徽标降低信息密度，提供流式摘要、操作提示与一键确认，减少等待与学习成本；在可靠性方面，系统在无网络或未配置模型密钥时自动切换到离线规则引擎，保证核心分类、抽取与时间解析仍可演示，模型连续失败时触发熔断并降级；在安全性方面，对邮件正文中的提示注入特征进行检测与隔离，对手机号、证件号、密钥等信息在日志与界面展示时脱敏，并提供接口限流与可选登录认证；在数据方面，使用 SQLite 事务、外键、索引与数据库版本迁移保障一致性，所有写操作均记录参数、结果、操作者与时间，支持审计与问题回溯。"),

("系统总体设计将采用",
 "系统采用轻量单体的分层架构：后端使用 Python 的 FastAPI 框架提供页面路由与 JSON、SSE 接口，使用 SQLite 完成数据持久化，通过 httpx 调用 OpenAI 兼容的大语言模型与文本向量接口；前端使用 Jinja2 模板、原生 HTML/CSS/JavaScript 以及 Fetch、EventSource 完成交互，无需独立的前端构建工程，便于部署与答辩演示。智能体内核为自研 ReAct 状态机，配合集中式提示词中心、结构化输出校验、工具注册表、混合检索记忆、成本计量与安全模块；开发与评估工具包括 Python 虚拟环境、unittest、Git 以及 pandas、scikit-learn、matplotlib 等数据分析与绘图依赖。"),
("模块设计按功能划分",
 "系统按职责划分为邮件接入解析、智能处理、智能体编排、工具与约束、记忆检索、计量与安全、Web 工作台等模块。数据库基于 SQLite 设计邮件表、待办任务表、日程事件表、确认请求表、执行日志表、记忆分块表、回复草稿表、模型调用成本表与版本元信息表，通过 email_id 等关联字段建立邮件与任务、日程、日志之间的联系，并为意图、状态、截止时间和日志所属邮件等高频查询建立索引。工具层采用统一注册与参数校验，区分只读工具与写工具，写工具必须经确认中心触发；记忆层通过文本哈希或向量接口生成嵌入，结合关键词召回、记忆类型权重与重排序提供上下文。各模块通过明确的函数接口与数据表协同，耦合较低，便于独立测试以及后续扩展真实的 IMAP/SMTP 邮件通道。"),
]

KT_REFS = [
"Yao S, Zhao J, Yu D, et al. ReAct: Synergizing Reasoning and Acting in Language Models[C]//Proceedings of the 11th International Conference on Learning Representations (ICLR). 2023.",
"Schick T, Dwivedi-Yu J, Dessì R, et al. Toolformer: Language Models Can Teach Themselves to Use Tools[C]//Advances in Neural Information Processing Systems 36 (NeurIPS). 2023.",
"Lewis P, Perez E, Piktus A, et al. Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks[C]//Advances in Neural Information Processing Systems 33 (NeurIPS). 2020: 9459-9474.",
"Wu Q, Bansal G, Zhang J, et al. AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation[C]//Conference on Language Modeling (COLM). 2024.",
"Brown T B, Mann B, Ryder N, et al. Language Models are Few-Shot Learners[C]//Advances in Neural Information Processing Systems 33 (NeurIPS). 2020: 1877-1901.",
"Vaswani A, Shazeer N, Parmar N, et al. Attention Is All You Need[C]//Advances in Neural Information Processing Systems 30 (NeurIPS). 2017: 5998-6008.",
"Devlin J, Chang M W, Lee K, et al. BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding[C]//Proceedings of NAACL-HLT. 2019: 4171-4186.",
"周志华. 机器学习[M]. 北京: 清华大学出版社, 2016.",
"李航. 统计学习方法[M]. 2版. 北京: 清华大学出版社, 2019.",
"Eric Matthes. Python编程：从入门到实践[M]. 袁国忠, 译. 2版. 北京: 人民邮电出版社, 2020.",
"FastAPI. FastAPI 官方文档[EB/OL]. [2026-12-01]. https://fastapi.tiangolo.com/.",
"SQLite Consortium. SQLite Documentation[EB/OL]. [2026-12-01]. https://www.sqlite.org/docs.html.",
"OpenAI. Function Calling Guide[EB/OL]. [2026-12-01]. https://platform.openai.com/docs/guides/function-calling.",
]

# ============ 数据库 9 张真实表 ============
# (英文名, 中文名, [(列名,类型,可空,主键,默认,备注), ...])
SCHEMA = [
("emails", "邮件信息表", [
 ("id","INTEGER","NOT NULL","PRIMARY KEY","-","邮件ID"),
 ("sender","TEXT","NOT NULL","-","-","发件人"),
 ("subject","TEXT","NOT NULL","-","-","邮件主题"),
 ("body","TEXT","NOT NULL","-","-","邮件正文"),
 ("recv_date","TEXT","NOT NULL","-","-","接收时间（评测基准日期）"),
 ("intent","TEXT","NULL","-","-","智能分类结果"),
 ("summary","TEXT","NULL","-","-","邮件摘要"),
 ("gold_intent","TEXT","NULL","-","-","人工标注意图（评测用）"),
 ("status","TEXT","NOT NULL","-","'received'","处理状态"),
 ("processed_at","TEXT","NULL","-","-","处理完成时间"),
]),
("todos", "待办任务表", [
 ("id","INTEGER","NOT NULL","PRIMARY KEY AUTOINCREMENT","-","待办ID"),
 ("email_id","INTEGER","NOT NULL","FOREIGN KEY","-","关联邮件ID"),
 ("task","TEXT","NOT NULL","-","-","待办内容"),
 ("owner","TEXT","NULL","-","-","责任人"),
 ("deadline_raw","TEXT","NULL","-","-","原始时间表达"),
 ("deadline_iso","TEXT","NULL","-","-","解析后的截止时间"),
 ("gold_deadline_iso","TEXT","NULL","-","-","人工标注截止时间（评测用）"),
 ("status","TEXT","NOT NULL","-","'pending'","任务状态"),
 ("source","TEXT","NOT NULL","-","'agent'","任务来源"),
]),
("calendar_events", "日程事件表", [
 ("id","INTEGER","NOT NULL","PRIMARY KEY AUTOINCREMENT","-","日程ID"),
 ("title","TEXT","NOT NULL","-","-","日程标题"),
 ("start_time","TEXT","NOT NULL","-","-","开始时间"),
 ("end_time","TEXT","NULL","-","-","结束时间"),
 ("reminder","TEXT","NULL","-","-","提醒设置"),
 ("email_id","INTEGER","NULL","FOREIGN KEY","-","来源邮件ID"),
 ("created_at","TEXT","NULL","-","CURRENT_TIMESTAMP","创建时间"),
]),
("confirm_requests", "写操作确认表", [
 ("id","INTEGER","NOT NULL","PRIMARY KEY AUTOINCREMENT","-","确认请求ID"),
 ("email_id","INTEGER","NULL","FOREIGN KEY","-","关联邮件ID"),
 ("tool_name","TEXT","NOT NULL","-","-","待执行工具名"),
 ("arguments","TEXT","NOT NULL","-","-","工具参数（JSON）"),
 ("status","TEXT","NOT NULL","-","'pending'","确认状态"),
 ("created_at","TEXT","NULL","-","CURRENT_TIMESTAMP","发起时间"),
 ("decided_at","TEXT","NULL","-","-","批准或拒绝时间"),
]),
("agent_logs", "智能体执行日志表", [
 ("id","INTEGER","NOT NULL","PRIMARY KEY AUTOINCREMENT","-","日志ID"),
 ("email_id","INTEGER","NULL","-","-","关联邮件ID"),
 ("ts","TEXT","NULL","-","CURRENT_TIMESTAMP","记录时间"),
 ("node","TEXT","NOT NULL","-","-","状态机节点"),
 ("action","TEXT","NULL","-","-","动作或工具名"),
 ("arguments","TEXT","NULL","-","-","调用参数"),
 ("result","TEXT","NULL","-","-","执行或观察结果"),
 ("operator","TEXT","NULL","-","-","操作者（agent/user）"),
 ("success","INTEGER","NOT NULL","-","1","是否成功"),
]),
("memory_chunks", "记忆分块表", [
 ("id","INTEGER","NOT NULL","PRIMARY KEY AUTOINCREMENT","-","记忆块ID"),
 ("email_id","INTEGER","NOT NULL","FOREIGN KEY","-","来源邮件ID"),
 ("chunk_text","TEXT","NOT NULL","-","-","记忆文本块"),
 ("embedding","TEXT","NULL","-","-","向量表示（JSON）"),
 ("mem_type","TEXT","NOT NULL","-","'episodic'","记忆类型：working/episodic/longterm"),
 ("weight","REAL","NOT NULL","-","1.0","检索权重"),
 ("created_at","TEXT","NULL","-","CURRENT_TIMESTAMP","创建时间"),
]),
("reply_drafts", "回复草稿表", [
 ("id","INTEGER","NOT NULL","PRIMARY KEY AUTOINCREMENT","-","草稿ID"),
 ("email_id","INTEGER","NOT NULL","FOREIGN KEY","-","关联邮件ID"),
 ("content","TEXT","NOT NULL","-","-","回复正文"),
 ("status","TEXT","NOT NULL","-","'draft'","草稿状态"),
 ("created_at","TEXT","NULL","-","CURRENT_TIMESTAMP","生成时间"),
]),
("cost_records", "模型调用成本表", [
 ("id","INTEGER","NOT NULL","PRIMARY KEY AUTOINCREMENT","-","记录ID"),
 ("email_id","INTEGER","NULL","-","-","关联邮件ID"),
 ("model","TEXT","NULL","-","-","模型名称"),
 ("prompt_tokens","INTEGER","NULL","-","0","提示Token数"),
 ("completion_tokens","INTEGER","NULL","-","0","生成Token数"),
 ("cost","REAL","NULL","-","0","估算费用"),
 ("latency","REAL","NULL","-","-","调用耗时（秒）"),
 ("ts","TEXT","NULL","-","CURRENT_TIMESTAMP","调用时间"),
]),
("schema_meta", "数据库版本元信息表", [
 ("key","TEXT","NOT NULL","PRIMARY KEY","-","配置键"),
 ("value","TEXT","NULL","-","-","配置值（如schema版本号）"),
]),
]

def fill_table(tbl, fields):
    need = len(fields)
    while len(tbl.rows) - 1 > need:
        tr = tbl.rows[-1]._tr
        tr.getparent().remove(tr)
    while len(tbl.rows) - 1 < need:
        last_tr = tbl.rows[-1]._tr
        new_tr = copy.deepcopy(last_tr)
        last_tr.addnext(new_tr)
    for ri, row in enumerate(fields, start=1):
        for ci, val in enumerate(row):
            set_cell(tbl.rows[ri].cells[ci], val)

def rebuild_db_section(doc):
    paras = doc.paragraphs
    start_i, _ = find_para(doc, "数据库设计")
    end_i, _ = find_para(doc, "四、主要参考文献")
    body = doc.element.body
    children = list(body.iterchildren())
    si = children.index(paras[start_i]._p)
    ei = children.index(paras[end_i]._p)
    region = children[si + 1:ei]

    groups = []
    buf = []
    for ch in region:
        if ch.tag == qn('w:p'):
            txt = Paragraph(ch, doc).text.strip()
            if txt:
                buf.append(ch)
        elif ch.tag == qn('w:tbl'):
            name_el = buf[-2] if len(buf) >= 2 else (buf[0] if buf else None)
            cap_el = buf[-1] if buf else None
            groups.append((name_el, cap_el, ch))
            buf = []
    print(f"[数据库] 模板示例表 {len(groups)} 张，写入真实表 {len(SCHEMA)} 张")

    for i, (name_el, cap_el, tbl_el) in enumerate(groups):
        if i < len(SCHEMA):
            en, cn, fields = SCHEMA[i]
            if name_el is not None:
                set_text(Paragraph(name_el, doc), f"{cn} ({en})")
            if cap_el is not None:
                set_text(Paragraph(cap_el, doc), f"表 3-{i+1} {cn}")
            fill_table(Table(tbl_el, doc), fields)
        else:
            for el in (name_el, cap_el, tbl_el):
                if el is not None:
                    el.getparent().remove(el)

def fill_cover(table, title, cls, sid, name, teacher, has_director):
    set_cell(table.rows[0].cells[0], "课题名称： " + title)
    set_cell(table.rows[3].cells[0], f"班    级：          {cls}")
    set_cell(table.rows[4].cells[0], f"学    号：         {sid}")
    set_cell(table.rows[5].cells[0], f"姓    名：            {name}")
    set_cell(table.rows[6].cells[0], f"指导教师：            {teacher}")
    if has_director:
        set_cell(table.rows[7].cells[0], "教研室主任：                              ")

PLACE_CLS = "【请填写班级，如软件231】"
PLACE_SID = "【请填写学号】"
PLACE_NAME = "【请填写姓名】"
TEACHER = "李威龙"
TITLE = "基于 Agent 的邮件智能处理与待办任务管理系统"

# ============ 生成开题报告 ============
print("== 开题报告 ==")
doc = Document(KT_TPL)
fill_cover(doc.tables[0], TITLE, PLACE_CLS, PLACE_SID, PLACE_NAME, TEACHER, False)
replace_by_prefix(doc, KT_MAP, "开题正文")
rebuild_db_section(doc)
replace_refs(doc, "四、主要参考文献目录", "五、", KT_REFS, "开题文献")
doc.save(KT_OUT)
print("已保存:", KT_OUT)

# ============ 任务书正文 ============
print("== 任务书 ==")
RW_MAP = [
("随着互联网技术的迅猛发展",
 "随着电子邮件成为办公与学习中任务传达、会议协调和信息通知的重要入口，用户在处理大量邮件时需要反复进行分类、摘要、待办登记与时间换算。传统邮件客户端的规则过滤和关键词检索难以理解邮件语义，也无法把邮件内容转化为可执行的任务与日程。为解决上述问题，本课题设计并实现“基于 Agent 的邮件智能处理与待办任务管理系统”。系统以大语言模型的函数调用与 ReAct 智能体机制为核心，自动完成邮件分类、摘要、待办与截止时间抽取，并联动任务、日历、提醒和回复工具，同时通过人工确认、执行日志与安全防护保证写操作可控，最终提供一个集邮件、待办、日程、确认与审计于一体的个人工作台，有助于提升个人办公自动化水平，并为智能体在办公场景的落地提供实践参考。"),
("1）主要研究内容",
 "1）主要研究内容 研究目标：研制一个可运行的邮件智能处理与待办任务管理系统，实现邮件接入解析、意图分类、摘要生成、待办与时间抽取、工具调用、日程与提醒管理、智能回复草拟、记忆检索、人工确认与执行审计等功能，并在自建标注邮件集上完成功能测试与对比评测。"),
("技术路线",
 "技术路线：采用 Python、FastAPI、SQLite 与 Jinja2 构建轻量 Web 系统，通过 OpenAI 兼容接口接入大语言模型（开发与测试使用 DeepSeek 系列模型），以函数调用和自研 ReAct 状态机实现规划、行动、观察与反思；使用中文规则时间解析器处理相对时间，使用关键词与向量混合检索实现 RAG 记忆，并通过人工确认队列、参数校验、待办去重与日程冲突检测、模型熔断降级、成本计量和安全中间件保障系统可靠运行；开发与测试工具包括 VS Code/PyCharm、Git、unittest 以及 pandas、scikit-learn、matplotlib 等评估依赖。"),
("功能需求",
 "功能需求：用户可导入或接入邮件，查看普通沟通、通知、待办、会议四类分类结果、摘要、待办事项与截止时间，在卡片式工作台中管理邮件、待办、日程和回复草稿，对创建、发送等写操作进行批准或拒绝，查看流式生成过程、智能回复流程日志、智能体执行日志、记忆检索结果与模型调用成本，并可在设置中心切换模型、运行模式以及安全与回复参数；系统应在未配置密钥或模型服务异常时降级为离线规则处理，保证核心流程可演示。"),
("性能需求",
 "性能需求：常规页面与查询接口在本地环境下响应时间一般不超过 2 秒，单封邮件的智能处理在模型接口正常时通常不超过 15 秒；系统支持邮件批量导入与逐封处理，意图分类、待办抽取与时间解析在测试集上达到较高准确率，工具调用具备参数校验与失败重试能力；系统应具备提示注入防护、敏感信息脱敏、接口限流和可选登录认证，能够优雅处理模型超时、参数错误与数据库冲突，并给出清晰的错误提示。"),
("2）基本要求",
 "2）基本要求 理论要求：掌握软件工程需求分析、概要设计与详细设计、数据库设计、软件测试和技术文档写作方法，理解大语言模型、函数调用、ReAct 智能体、检索增强生成以及中文时间表达解析等相关技术。实践要求：完成系统编码、单元测试、端到端验证与对比实验，撰写毕业设计说明书并准备答辩演示材料。规范性要求：代码结构清晰、命名规范，数据库设计与接口说明完备，毕业设计说明书严格遵循学校论文格式规范，引用资料真实、著录格式符合要求。"),
("3）预期成果",
 "3）预期成果 软件作品：一个可运行的邮件智能处理与待办任务管理系统，包含后端服务、数据库与 Web 工作台；毕业设计说明书：一份包含需求分析、系统设计、详细实现、系统测试与实验分析的说明书；配套材料：完整源代码、测试邮件数据集、实验结果与图表、答辩演示文稿及相关设计文档。"),
]

RW_REFS = KT_REFS[:10]

doc2 = Document(RW_TPL)
fill_cover(doc2.tables[0], TITLE, PLACE_CLS, PLACE_SID, PLACE_NAME, TEACHER, True)
replace_by_prefix(doc2, RW_MAP, "任务书正文")
replace_refs(doc2, "五、主要参考文献", None, RW_REFS, "任务书文献")
doc2.save(RW_OUT)
print("已保存:", RW_OUT)
print("全部完成。")
