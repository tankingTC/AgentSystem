"""FastAPI 应用入口（优化版）。

启动时建表迁移、恢复僵尸状态；中间件接入限流与登录认证；
默认仅监听本地回环地址，降低暴露面。
"""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from db.database import init_schema
from security import auth
from security.rate_limit import check
from web.routes import router

app = FastAPI(title="邮件智能处理与待办任务管理系统")
app.mount("/static", StaticFiles(directory="web/static"), name="static")


@app.middleware("http")
async def guard(request: Request, call_next):
    ip = request.client.host if request.client else "unknown"
    from app_settings import get as get_setting
    if get_setting("enable_rate_limit") and not check(ip):
        from fastapi.responses import JSONResponse
        return JSONResponse({"detail": "请求过于频繁，请稍后再试"}, status_code=429)
    if not auth.is_authenticated(request) and \
            request.url.path not in ("/login",) and \
            not request.url.path.startswith("/static"):
        return RedirectResponse("/login", status_code=302)
    return await call_next(request)


@app.get("/login")
def login_get():
    return auth.login_page()


@app.post("/login")
async def login_submit(request: Request):
    form = await request.form()
    if auth.verify(form.get("username", ""), form.get("password", "")):
        resp = RedirectResponse("/", status_code=302)
        resp.set_cookie(auth.SESSION_COOKIE, auth.issue_session(),
                        httponly=True, samesite="lax")
        return resp
    return auth.login_page("用户名或密码错误")


@app.get("/logout")
def logout():
    resp = RedirectResponse("/login", status_code=302)
    resp.delete_cookie(auth.SESSION_COOKIE)
    return resp


@app.on_event("startup")
def startup() -> None:
    init_schema()
    import services.event_bus  # noqa: F401  注册日志事件钩子
    from agent.state_machine import recover_stuck
    recover_stuck()


@app.get("/api/health")
def health() -> dict:
    from config import use_llm
    return {"status": "ok", "llm_enabled": use_llm()}


app.include_router(router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=False)
