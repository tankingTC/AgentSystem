# -*- coding: utf-8 -*-
"""进程内事件总线：把日志事件实时推送给 SSE 订阅者。

- 订阅发生在 async 端点，记录主事件循环并返回 asyncio.Queue
- 发布来自状态机所在的工作线程，通过 call_soon_threadsafe 线程安全投递
- 以 email_id 作为频道键；无订阅者时发布为空操作，不增加额外开销
"""
from __future__ import annotations

import asyncio
from collections import defaultdict

from db.database import register_log_hook


class EventBus:
    def __init__(self) -> None:
        self._subs: dict[str, list[asyncio.Queue]] = defaultdict(list)
        self._loop: asyncio.AbstractEventLoop | None = None

    def subscribe(self, channel: str) -> asyncio.Queue:
        """在 async 上下文中订阅频道，返回接收事件的队列。"""
        self._loop = asyncio.get_running_loop()
        queue: asyncio.Queue = asyncio.Queue(maxsize=200)
        self._subs[channel].append(queue)
        return queue

    def unsubscribe(self, channel: str, queue: asyncio.Queue) -> None:
        if queue in self._subs.get(channel, []):
            self._subs[channel].remove(queue)

    def publish(self, channel: str, event: dict) -> None:
        """可从任意线程调用；订阅者为空则直接返回。"""
        queues = self._subs.get(channel)
        if not queues or self._loop is None:
            return
        for queue in list(queues):
            try:
                self._loop.call_soon_threadsafe(queue.put_nowait, event)
            except (RuntimeError, asyncio.QueueFull):
                pass


bus = EventBus()


def _on_log(event: dict) -> None:
    bus.publish(str(event["email_id"]), event)


# 注册即生效：database 每次写日志都会转发到对应邮件频道
register_log_hook(_on_log)
