"""真实 LLM 连通性验证：确认模型可用、业务函数跑通。"""
from config import use_llm
from ingestion.models import Email
from intelligence.llm_client import route_model, llm_classify, llm_summarize

print("LLM 模式启用:", use_llm())
print("轻量任务路由模型:", route_model("light"))
print("重量任务路由模型:", route_model("heavy"))

email = Email(
    id=999, sender="pm@corp.com", subject="请提交项目周报",
    body="请在本周五17:00前把本周项目进展整理成周报发给我。",
    recv_date="2026-11-05")

intent, conf = llm_classify(email)
print("真实分类:", intent, "置信度:", conf)
print("真实摘要:", llm_summarize(email))
