"""真实 LLM 端到端验证：处理一封邮件 → 人工确认 → 成本看板。"""
from db.database import init_schema
from agent.state_machine import run, decide
from tools.metering import cost_summary

init_schema()  # 全新建库
result = run(9)
print("处理结果:", result)

# 找到该邮件的待确认请求并自动批准
from db.database import get_conn
with get_conn() as conn:
    rows = conn.execute(
        "SELECT id FROM confirm_requests WHERE email_id=9 AND status='pending'"
    ).fetchall()
for r in rows:
    print("确认结果:", decide(r["id"], True))

print("成本看板:", cost_summary)
