"""官方 QQ 机器人 OpenAPI：access_token 管理 + 发消息。

文档：https://bot.qq.com/wiki/develop/api-v2/
- 统一域名 https://api.bot.qq.com（v5 起）
- token: POST /app/getAppAccessToken，HTTP 200 也可能返回业务 code 错误
- 发群消息: POST /v2/groups/{group_openid}/messages
  被动回复需带 msg_id；主动消息无 msg_id（受平台配额限制）
"""
from __future__ import annotations

import asyncio
import logging
import time

import aiohttp

log = logging.getLogger("qq_api")


class QQApi:
    def __init__(self, appid: str, secret: str, base: str = "https://api.bot.qq.com", timeout: int = 30):
        self.appid = str(appid)
        self.secret = secret
        self.base = base.rstrip("/")
        self.timeout = timeout
        self._token: str | None = None
        self._expire_at = 0.0
        self._lock = asyncio.Lock()

    async def _fetch_token(self, sess: aiohttp.ClientSession) -> str:
        url = self.base + "/app/getAppAccessToken"
        payload = {"appId": self.appid, "clientSecret": self.secret}
        async with sess.post(url, json=payload) as resp:
            data = await resp.json(content_type=None)
        # 业务错误可能 HTTP 200，必须看 code
        if data.get("code") not in (None, 0):
            raise RuntimeError(f"获取 token 失败: code={data.get('code')} msg={data.get('message')}")
        token = data.get("access_token")
        if not token:
            raise RuntimeError(f"获取 token 失败: 响应无 access_token: {str(data)[:200]}")
        ttl = int(data.get("expires_in", 7200))
        self._token = token
        self._expire_at = time.time() + max(60, ttl - 120)  # 提前 2 分钟过期
        log.info("access_token 已刷新，有效期 %ss", ttl)
        return token

    async def token(self, sess: aiohttp.ClientSession | None = None) -> str:
        if self._token and time.time() < self._expire_at:
            return self._token
        async with self._lock:
            if self._token and time.time() < self._expire_at:
                return self._token
            if sess is not None:
                return await self._fetch_token(sess)
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout)) as s:
                return await self._fetch_token(s)

    async def headers(self, sess: aiohttp.ClientSession | None = None) -> dict:
        tok = await self.token(sess)
        return {"Authorization": f"QQBot {tok}", "Content-Type": "application/json"}

    async def gateway(self) -> str:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout)) as s:
            h = await self.headers(s)
            async with s.get(self.base + "/gateway/bot", headers=h) as resp:
                data = await resp.json(content_type=None)
            if data.get("code") not in (None, 0):
                raise RuntimeError(f"获取 gateway 失败: {data}")
            url = data.get("url")
            if not url:
                raise RuntimeError(f"gateway 响应无 url: {data}")
            return url

    async def send_group(self, group_openid: str, text: str, msg_id: str | None = None) -> dict:
        """发群消息。msg_id 存在=被动回复（可靠）；否则=主动消息（受配额）。"""
        url = f"{self.base}/v2/groups/{group_openid}/messages"
        payload: dict = {"content": text}
        if msg_id:
            payload["msg_id"] = msg_id
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout)) as s:
            h = await self.headers(s)
            async with s.post(url, json=payload, headers=h) as resp:
                data = await resp.json(content_type=None)
        code = data.get("code")
        if code not in (None, 0):
            raise RuntimeError(f"发消息失败 code={code} msg={data.get('message')}")
        return data
