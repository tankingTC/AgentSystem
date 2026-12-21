"""看板页面渲染检查。"""
from fastapi.testclient import TestClient
from app import app

r = TestClient(app).get("/dashboard")
print("/dashboard =>", r.status_code)
print(r.text[:200])
