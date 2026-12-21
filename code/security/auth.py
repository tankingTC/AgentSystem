"""简单登录认证（对应优化方案 F）。

默认仅监听本地、不强制登录；设置环境变量 ENABLE_AUTH=1 后，
除登录页与静态资源外的全部路由需携带有效会话。
"""
from __future__ import annotations

import os
import secrets

from fastapi import Request
from fastapi.responses import HTMLResponse, RedirectResponse

SESSION_COOKIE = "mailagent_session"
_sessions: set[str] = set()


def enabled() -> bool:
    return os.getenv("ENABLE_AUTH", "0") == "1"


def _credentials() -> tuple[str, str]:
    return (os.getenv("AUTH_USER", "admin"),
            os.getenv("AUTH_PASSWORD", "admin123"))


def verify(username: str, password: str) -> bool:
    u, p = _credentials()
    return secrets.compare_digest(username, u) and \
        secrets.compare_digest(password, p)


def issue_session() -> str:
    token = secrets.token_urlsafe(24)
    _sessions.add(token)
    return token


def is_authenticated(request: Request) -> bool:
    if not enabled():
        return True
    return request.cookies.get(SESSION_COOKIE) in _sessions


LOGIN_PAGE = """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>登录</title><style>body{font-family:"Microsoft YaHei";background:#f4f6fa;
display:flex;align-items:center;justify-content:center;height:100vh;margin:0}
.box{background:#fff;padding:32px;border-radius:12px;box-shadow:0 8px 30px #0001;width:300px}
input{width:100%;padding:10px;margin:8px 0;border:1px solid #ddd;border-radius:8px;box-sizing:border-box}
button{width:100%;padding:10px;border:0;border-radius:8px;background:#2563eb;color:#fff;cursor:pointer}
h2{margin:0 0 16px;font-size:16px}</style></head><body>
<form class="box" method="post" action="/login"><h2>工作台登录</h2>
<input name="username" placeholder="用户名" autofocus>
<input name="password" type="password" placeholder="密码">
<button type="submit">登录</button>{msg}</form></body></html>"""


def login_page(msg: str = "") -> HTMLResponse:
    return HTMLResponse(LOGIN_PAGE.format(
        msg=f'<p style="color:#dc2626;font-size:13px">{msg}</p>' if msg else ""))
