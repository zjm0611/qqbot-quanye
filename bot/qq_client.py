"""官方 QQ 机器人 WebSocket 客户端：连接、鉴权、心跳、断线重连、事件回调。

payload: {"op": int, "d": ..., "s": seq|None, "t": event_name|None}
op: 0 Dispatch / 1 Heartbeat / 2 Identify / 6 Resume / 7 Reconnect / 9 Invalid Session / 10 Hello / 11 ACK
"""
from __future__ import annotations

import asyncio
import logging

import aiohttp

from .qq_api import QQApi

log = logging.getLogger("qq_ws")

INTENT_GROUP_C2C = 1 << 25   # GROUP_AND_C2C_EVENT：群@消息 + 私聊


class QQClient:
    def __init__(self, api: QQApi, on_event, intents: int = INTENT_GROUP_C2C):
        self.api = api
        self.on_event = on_event
        self.intents = intents
        self._session_id: str | None = None
        self._seq: int | None = None
        self._closed = False

    async def run(self) -> None:
        backoff = 3
        while not self._closed:
            try:
                url = await self.api.gateway()
                log.info("连接官方网关: %s", url.split("?")[0])
                async with aiohttp.ClientSession() as sess:
                    await self._ws_loop(sess, url)
                backoff = 3
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                log.warning("网关连接异常: %s，%ss 后重连", e, backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 120)

    async def _ws_loop(self, sess: aiohttp.ClientSession, url: str) -> None:
        async with sess.ws_connect(url, heartbeat=None) as ws:
            hello = await ws.receive_json()
            interval = int(hello.get("d", {}).get("heartbeat_interval", 45000)) / 1000
            # 鉴权：有 session 则 resume，否则 identify
            if self._session_id and self._seq is not None:
                tok = await self.api.token(sess)
                await ws.send_json({"op": 6, "d": {"token": f"QQBot {tok}",
                                    "session_id": self._session_id, "seq": self._seq}})
                log.info("Resume 会话 session=%s seq=%s", self._session_id, self._seq)
            else:
                tok = await self.api.token(sess)
                await ws.send_json({"op": 2, "d": {"token": f"QQBot {tok}",
                                    "intents": self.intents, "shard": [0, 1],
                                    "properties": {"$os": "linux", "$browser": "qqbot", "$device": "qqbot"}}})
                log.info("Identify 已发送")

            async def heartbeat():
                while not ws.closed:
                    await asyncio.sleep(interval)
                    await ws.send_json({"op": 1, "d": self._seq})

            hb = asyncio.create_task(heartbeat())
            try:
                async for msg in ws:
                    if msg.type != aiohttp.WSMsgType.TEXT:
                        continue
                    try:
                        data = msg.json()
                    except Exception:  # noqa: BLE001
                        continue
                    await self._handle(data, ws)
            finally:
                hb.cancel()

    async def _handle(self, data: dict, ws) -> None:
        op = data.get("op")
        if op == 10:
            return
        if op == 11:
            return
        if op == 0:
            if data.get("s") is not None:
                self._seq = data["s"]
            t = data.get("t")
            d = data.get("d", {})
            if t == "READY":
                self._session_id = d.get("session_id")
                log.info("READY session=%s bot=%s", self._session_id, (d.get("user") or {}).get("id"))
                return
            if t == "RESUMED":
                log.info("RESUMED 成功")
                return
            if t in ("GROUP_AT_MESSAGE_CREATE", "C2C_MESSAGE_CREATE", "GROUP_MESSAGE_CREATE"):
                asyncio.create_task(self._safe_event(t, d))
            return
        if op == 7:
            log.info("收到 Reconnect，准备重连")
            await ws.close()
            return
        if op == 9:
            log.info("Invalid Session，清除会话重新 Identify")
            self._session_id = None
            self._seq = None
            return

    async def _safe_event(self, t: str, d: dict) -> None:
        try:
            await self.on_event(t, d)
        except Exception:  # noqa: BLE001
            log.exception("事件处理失败 t=%s", t)
