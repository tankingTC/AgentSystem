# -*- coding: utf-8 -*-
"""真实 IMAP 适配器（对应论文 5.2）。

使用标准库 imaplib + email，通过授权码（非网页登录密码）连接 IMAP，
拉取邮件并解析为统一 Email 模型。无授权码时由工厂回退到 MockMailAdapter，
保证离线可演示。本模块不引入第三方依赖。
"""
from __future__ import annotations

import email
import html as html_lib
import imaplib
import re
from email import policy
from email.header import decode_header, make_header
from email.utils import parseaddr, parsedate_to_datetime

from ingestion.models import Attachment, Email


class ImapMailAdapter:
    def __init__(self, host: str, username: str, password: str,
                 port: int = 993, use_ssl: bool = True) -> None:
        self.host = host
        self.username = username
        self.password = password
        self.port = port
        self.use_ssl = use_ssl
        self.seen_uids: set[str] = set()
        self.uid_map: dict[int, str] = {}

    def _connect(self) -> imaplib.IMAP4:
        if self.use_ssl:
            conn = imaplib.IMAP4_SSL(self.host, self.port)
        else:
            conn = imaplib.IMAP4(self.host, self.port)
        conn.login(self.username, self.password)
        conn.select("INBOX")
        return conn

    @staticmethod
    def _decode_subject(raw: str | None) -> str:
        if not raw:
            return "(无主题)"
        try:
            return str(make_header(decode_header(raw))).strip()
        except Exception:
            return raw.strip()

    @staticmethod
    def _extract_body(msg) -> str:
        # 优先纯文本部分
        part = msg.get_body(preferencelist=("plain",))
        if part is not None:
            try:
                return part.get_content().strip()
            except Exception:
                payload = part.get_payload(decode=True) or b""
                return payload.decode(
                    part.get_content_charset() or "utf-8",
                    errors="ignore").strip()
        # 退而求其次：HTML 去标签
        html_part = msg.get_body(preferencelist=("html",))
        if html_part is not None:
            try:
                raw = html_part.get_content()
            except Exception:
                raw = (html_part.get_payload(decode=True) or b"").decode(
                    html_part.get_content_charset() or "utf-8", errors="ignore")
            raw = re.sub(r"(?is)<(script|style).*?</\1>", "", raw)
            raw = re.sub(r"(?s)<[^>]+>", "", raw)
            return html_lib.unescape(raw).strip()
        return ""

    @staticmethod
    def _extract_attachments(msg) -> list[Attachment]:
        result = []
        for att in msg.iter_attachments():
            filename = att.get_filename()
            if filename:
                result.append(Attachment(
                    filename=filename,
                    content_type=att.get_content_type()))
        return result

    def fetch_all(self, limit: int | None = None) -> list[Email]:
        conn = self._connect()
        try:
            typ, data = conn.uid("SEARCH", None, "ALL")
            if typ != "OK":
                return []
            uids = data[0].split()
            if limit:
                uids = uids[-limit:]

            emails: list[Email] = []
            seq = 1
            for uid in uids:
                uid_s = uid.decode()
                typ, msg_data = conn.uid("FETCH", uid, "(RFC822)")
                if typ != "OK" or not msg_data or not msg_data[0]:
                    continue
                msg = email.message_from_bytes(
                    msg_data[0][1], policy=policy.default)

                sender = parseaddr(msg["From"] or "")[1] or msg["From"] or ""
                subject = self._decode_subject(msg["Subject"])
                body = self._extract_body(msg)

                recv_date = None
                if msg["Date"]:
                    try:
                        recv_date = parsedate_to_datetime(
                            msg["Date"]).date().isoformat()
                    except Exception:
                        recv_date = None

                emails.append(Email(
                    id=seq, sender=sender, subject=subject, body=body,
                    recv_date=recv_date or "1970-01-01",
                    attachments=self._extract_attachments(msg),
                ))
                self.uid_map[seq] = uid_s
                self.seen_uids.add(uid_s)
                seq += 1
            return emails
        finally:
            try:
                conn.close()
            except Exception:
                pass
            conn.logout()
