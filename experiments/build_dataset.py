# -*- coding: utf-8 -*-
"""构建带人工标注的测试邮件集（自建数据集）。
输出：data/test_emails.json 与 data/test_emails.csv
意图类别：notice 通知 / todo 待办 / meeting 会议 / general 普通沟通
基准接收日期 recv_date=2026-11-05（周三），deadline_iso 为相对时间的金标准解析。
"""
import json
import csv
import os

BASE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data'))
os.makedirs(BASE, exist_ok=True)
RECV = '2026-11-05'

E = []
def add(i, sender, subject, body, intent, todos=None):
    E.append({'id': i, 'recv_date': RECV, 'sender': sender, 'subject': subject,
              'body': body, 'intent': intent, 'todos': todos or []})

# ---- 通知类 notice（8）----
add(1, 'hr@corp.com', '关于调整冬季作息时间的通知',
    '各位同事：自11月9日起实行冬季作息，上午上班时间调整为8:30，下班时间为17:30，请知悉并相互转告。',
    'notice')
add(2, 'it@corp.com', '系统本周六停机维护通知',
    '计划于本周六0:00至6:00对办公系统进行停机维护，期间系统无法登录，请提前保存工作，无需回复。',
    'notice')
add(3, 'admin@corp.com', '办公楼消防演练通知',
    '定于11月12日下午15:00在办公楼开展消防演练，届时将有警报声，请保持镇定并配合疏散。',
    'notice')
add(4, 'finance@corp.com', '关于报销截止时间的通知',
    '本年度费用报销受理截止至11月30日，逾期将并入下一年度处理，请大家留意时间节点。',
    'notice')
add(5, 'library@univ.edu', '图书馆开放时间调整公告',
    '考试周期间图书馆延长开放至22:30，具体安排见官网，本公告仅供查阅。',
    'notice')
add(6, 'hr@corp.com', '年度体检安排通知',
    '员工年度体检安排在11月17日至21日，请按部门预约时段前往体检中心。',
    'notice')
add(7, 'security@corp.com', '加强门禁管理的通知',
    '即日起进入办公区须刷卡并配合核验，访客需登记，本通知长期有效。',
    'notice')
add(8, 'admin@corp.com', '元旦放假安排通知',
    '根据国家安排，元旦放假1天，具体调休日程另行通知，请提前做好工作安排。',
    'notice')

# ---- 待办类 todo（8）----
add(9, 'pm@corp.com', '请提交项目周报',
    '请在本周五17:00前把本周项目进展和下周计划整理成周报发给我，注意标注风险项。',
    'todo', [{'task': '提交项目周报', 'deadline_raw': '本周五17:00', 'deadline_iso': '2026-11-06T17:00'}])
add(10, 'leader@corp.com', '修改方案第三版',
    '客户对预算部分有意见，麻烦下周三前完成方案修改并回传，我再统一汇报。',
    'todo', [{'task': '修改方案并回传', 'deadline_raw': '下周三前', 'deadline_iso': '2026-11-11'}])
add(11, 'finance@corp.com', '请补充发票材料',
    '你的报销单缺少住宿发票，请于11月10日前补交到财务室，否则无法入账。',
    'todo', [{'task': '补交住宿发票', 'deadline_raw': '11月10日前', 'deadline_iso': '2026-11-10'}])
add(12, 'qa@corp.com', '回归测试待确认',
    '新版本已部署测试环境，请在月底前完成核心流程回归测试并提交缺陷清单。',
    'todo', [{'task': '完成回归测试并提交缺陷清单', 'deadline_raw': '月底前', 'deadline_iso': '2026-11-30'}])
add(13, 'mentor@univ.edu', '开题材料请尽快确认',
    '开题报告我已批注，请明天下午3点前确认修改意见并回我一版，以便安排评审。',
    'todo', [{'task': '确认开题修改意见并回传', 'deadline_raw': '明天下午3点前', 'deadline_iso': '2026-11-06T15:00'}])
add(14, 'client@corp.com', '合同条款核对',
    '附件合同请核对第五条付款条款，下周五前给我反馈，确认无误后走盖章流程。',
    'todo', [{'task': '核对合同条款并反馈', 'deadline_raw': '下周五前', 'deadline_iso': '2026-11-13'}])
add(15, 'dev@corp.com', '接口文档更新',
    '请在本周三下班前更新用户中心接口文档并同步到知识库，前端还在等字段说明。',
    'todo', [{'task': '更新接口文档并同步', 'deadline_raw': '本周三下班前', 'deadline_iso': '2026-11-05T18:00'}])
add(16, 'hr@corp.com', '培训报名表',
    '请有意参加技能培训的同事在11月20日前完成线上报名，名额有限先到先得。',
    'todo', [{'task': '完成培训线上报名', 'deadline_raw': '11月20日前', 'deadline_iso': '2026-11-20'}])

# ---- 会议类 meeting（8）----
add(17, 'pm@corp.com', '项目周会邀请',
    '定于本周五10:00在3号会议室召开项目周会，议题为进度同步与风险评审，请准时参加。',
    'meeting', [{'task': '参加项目周会', 'deadline_raw': '本周五10:00', 'deadline_iso': '2026-11-06T10:00'}])
add(18, 'leader@corp.com', '需求评审会通知',
    '下周一14:00在腾讯会议进行需求评审，请提前阅读附件需求文档并准备意见。',
    'meeting', [{'task': '参加需求评审会', 'deadline_raw': '下周一14:00', 'deadline_iso': '2026-11-09T14:00'}])
add(19, 'admin@corp.com', '季度总结会',
    '11月25日9:30在大会议室召开季度总结会，各部门负责人需准备10分钟汇报。',
    'meeting', [{'task': '参加季度总结会并汇报', 'deadline_raw': '11月25日9:30', 'deadline_iso': '2026-11-25T09:30'}])
add(20, 'pm@corp.com', '站会改期通知',
    '明日站会改到明天上午9:15，地点不变，时长约15分钟，请相互提醒。',
    'meeting', [{'task': '参加站会', 'deadline_raw': '明天上午9:15', 'deadline_iso': '2026-11-06T09:15'}])
add(21, 'client@corp.com', '对接会议安排',
    '建议下周三15:00开一次对接会确认联调计划，如时间冲突请今天内回复我调整。',
    'meeting', [{'task': '参加对接会', 'deadline_raw': '下周三15:00', 'deadline_iso': '2026-11-11T15:00'}])
add(22, 'hr@corp.com', '新员工培训会',
    '11月16日10:00在培训室举行新员工培训会，请相关人员提前10分钟到场。',
    'meeting', [{'task': '参加新员工培训会', 'deadline_raw': '11月16日10:00', 'deadline_iso': '2026-11-16T10:00'}])
add(23, 'leader@corp.com', '紧急线上会议',
    '今天16:30临时拉一个线上会议讨论线上故障，请相关同学立即入会，收到请回复。',
    'meeting', [{'task': '参加紧急线上会议', 'deadline_raw': '今天16:30', 'deadline_iso': '2026-11-05T16:30'}])
add(24, 'pm@corp.com', '迭代复盘会',
    '本周五16:00在5号会议室召开迭代复盘会，请各自准备做得好与待改进项。',
    'meeting', [{'task': '参加迭代复盘会', 'deadline_raw': '本周五16:00', 'deadline_iso': '2026-11-06T16:00'}])

# ---- 普通沟通 general（8）----
add(25, 'colleague@corp.com', '资料分享',
    '这是上次提到的技术资料，发你一份备用，有空看看就行，不用专门回复。',
    'general')
add(26, 'client@corp.com', '感谢支持',
    '感谢上周的配合，项目推进很顺利，后续保持沟通，祝工作顺利。',
    'general')
add(27, 'colleague@corp.com', '午餐约一下',
    '中午要不要一起去楼下吃饭？12点大堂见，想吃什么随时说。',
    'general')
add(28, 'friend@univ.edu', '近况问候',
    '好久不见，最近忙不忙？周末有空的话出来聚一下，看到消息回我即可。',
    'general')
add(29, 'leader@corp.com', '收到，辛苦了',
    '材料我看过了，没有问题，先这样，后续有需要我再找你。',
    'general')
add(30, 'colleague@corp.com', '会议纪要存档',
    '附上昨天会议的纪要供存档参考，里面没有需要你处理的事项，知悉即可。',
    'general')
add(31, 'client@corp.com', '咨询产品信息',
    '想了解一下贵司产品的报价区间，方便的话简单介绍一下，暂不需要正式方案。',
    'general')
add(32, 'colleague@corp.com', '文件已找到',
    '你要找的模板在共享盘公共目录里，我顺手发你一份，不用再找了。',
    'general')

with open(os.path.join(BASE, 'test_emails.json'), 'w', encoding='utf-8') as f:
    json.dump(E, f, ensure_ascii=False, indent=2)

with open(os.path.join(BASE, 'test_emails.csv'), 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.writer(f)
    w.writerow(['id', 'recv_date', 'sender', 'subject', 'intent', 'n_todos', 'todos_json'])
    for m in E:
        w.writerow([m['id'], m['recv_date'], m['sender'], m['subject'], m['intent'],
                    len(m['todos']), json.dumps(m['todos'], ensure_ascii=False)])

from collections import Counter
print('total:', len(E))
print('intent dist:', dict(Counter(m['intent'] for m in E)))
print('todos count:', sum(len(m['todos']) for m in E))
