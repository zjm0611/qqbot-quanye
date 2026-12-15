"""OneBot v11 正向 WebSocket 客户端（NapCat 作为 WS 服务端，本进程作为客户端连接）。

只用 aiohttp，不引入额外依赖。断线后指数退避重连。
"""
from __future__ import annotations

import asyncio
import json
import logging

import aiohttp

log = logging.getLogger("onebot")


class OneBot:
    def __init__(self, ws_url: str, access_token: str = "", on_event=None):
        self.ws_url = ws_url
        self.access_token = access_token or ""
        self.on_event = on_event
        self._ws = None
        self._echo = 0
        self._pending: dict[str, asyncio.Future] = {}
        self._closed = False

    def _headers(self) -> dict:
        h = {}
        if self.access_token:
            h["Authorization"] = f"Bearer {self.access_token}"
        return h

    async def connect(self) -> None:
        url = self.ws_url
        if self.access_token and "?" not in url:
            url = f"{url}?access_token={self.access_token}"
        self._ws = await aiohttp.ClientSession(headers=self._headers()).ws_connect(
            url, heartbeat=30, max_msg_size=0
        )
        log.info("已连接 OneBot: %s", self.ws_url)

    async def run(self) -> None:
        backoff = 3
        while not self._closed:
            try:
                await self.connect()
                backoff = 3
                await self._read_loop()
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                log.warning("OneBot 连接异常: %s，%s 秒后重连", e, backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60)

    async def _read_loop(self) -> None:
        assert self._ws is not None
        async for msg in self._ws:
            if msg.type != aiohttp.WSMsgType.TEXT:
                continue
            try:
                data = json.loads(msg.data)
            except Exception:  # noqa: BLE001
                continue
            echo = data.get("echo")
            if echo is not None and echo in self._pending:
                fut = self._pending.pop(echo)
                if not fut.done():
                    fut.set_result(data)
                continue
            if data.get("post_type") and self.on_event:
                asyncio.create_task(self._safe_event(data))

    async def _safe_event(self, data: dict) -> None:
        try:
            await self.on_event(data)
        except Exception:  # noqa: BLE001
            log.exception("处理事件失败")

    async def call(self, action: str, params: dict | None = None, timeout: float = 15) -> dict:
        if self._ws is None or self._ws.closed:
            raise ConnectionError("OneBot 未连接")
        self._echo += 1
        echo = f"c{self._echo}"
        fut = asyncio.get_running_loop().create_future()
        self._pending[echo] = fut
        await self._ws.send_str(json.dumps({"action": action, "params": params or {}, "echo": echo}, ensure_ascii=False))
        try:
            return await asyncio.wait_for(fut, timeout)
        finally:
            self._pending.pop(echo, None)

    async def send_group_text(self, group_id: int, text: str, at_qq: int | str | None = None) -> dict:
        segs = []
        if at_qq is not None:
            segs.append({"type": "at", "data": {"qq": str(at_qq)}})
            segs.append({"type": "text", "data": {"text": " " + text}})
        else:
            segs.append({"type": "text", "data": {"text": text}})
        return await self.call("send_group_msg", {"group_id": int(group_id), "message": segs})

    async def close(self) -> None:
        self._closed = True
        if self._ws is not None and not self._ws.closed:
            await self._ws.close()
