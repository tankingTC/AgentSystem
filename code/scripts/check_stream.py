"""SSE 流式端点检查。"""
from fastapi.testclient import TestClient
from app import app

client = TestClient(app)
with client.stream("GET", "/api/emails/9/stream") as resp:
    print("status:", resp.status_code, "content-type:", resp.headers.get("content-type"))
    chunks = []
    for line in resp.iter_lines():
        if line and line.startswith("data:"):
            chunks.append(line[5:].strip())
text = "".join(c for c in chunks if c != "[DONE]")
print("流式拼接摘要:", text)
print("结束标记:", "[DONE]" in chunks)
