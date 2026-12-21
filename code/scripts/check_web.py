"""用 TestClient 定位页面渲染错误。"""
import traceback

from fastapi.testclient import TestClient

from app import app

client = TestClient(app)
for path in ["/", "/todos", "/calendar", "/confirms", "/logs", "/emails/9"]:
    try:
        resp = client.get(path)
        print(path, "=>", resp.status_code)
        if resp.status_code != 200:
            print(resp.text[:1500])
    except Exception:
        traceback.print_exc()
