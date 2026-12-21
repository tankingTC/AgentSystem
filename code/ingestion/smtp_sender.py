# -*- coding: utf-8 -*-
"""SMTP 发送器（对应论文 5.2）。

使用标准库 smtplib，通过授权码登录后发送邮件；SSL 直连（465）或
STARTTLS（587）。写操作仍由上层状态机的人工确认拦截，批准后才调用本类。
"""
from __future__ import annotations

import smtplib
import uuid
from email.message import EmailMessage


class SmtpSender:
    def __init__(self, host: str, username: str, password: str,
                 port: int = 465, use_ssl: bool = True) -> None:
        self.host = host
        self.username = username
        self.password = password
        self.port = port
        self.use_ssl = use_ssl

    def send(self, to: str, subject: str, content: str) -> str:
        msg = EmailMessage()
        msg["From"] = self.username
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(content)

        if self.use_ssl:
            client = smtplib.SMTP_SSL(self.host, self.port, timeout=30)
        else:
            client = smtplib.SMTP(self.host, self.port, timeout=30)
        with client:
            if not self.use_ssl:
                client.starttls()
            client.login(self.username, self.password)
            client.send_message(msg)
        return f"<{uuid.uuid4().hex}@{self.host}>"
