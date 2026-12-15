"""OpenAI 兼容的 LLM 调用（DeepSeek flash 原生识图，改 base_url + model 即可）。"""
from __future__ import annotations

import base64
import logging

import aiohttp

log = logging.getLogger("llm")


async def chat(cfg: dict, system: str, user: str, history: list[dict] | None = None) -> str:
    llm = cfg["llm"]
    if not llm.get("api_key"):
        raise RuntimeError("config.json 里 llm.api_key 还没填")
    base = llm["base_url"].rstrip("/")
    url = base + "/chat/completions" if not base.endswith("/chat/completions") else base
    messages = [{"role": "system", "content": system}]
    if history:
        messages.extend(history[-4:])
    messages.append({"role": "user", "content": user})
    payload = {
        "model": llm["model"],
        "messages": messages,
        "temperature": 0.5,
        "max_tokens": int(llm.get("max_tokens", 900)),
        "stream": False,
    }
    headers = {"Authorization": f"Bearer {llm['api_key']}", "Content-Type": "application/json"}
    timeout = aiohttp.ClientTimeout(total=int(llm.get("timeout", 60)))
    async with aiohttp.ClientSession(timeout=timeout) as sess:
        async with sess.post(url, json=payload, headers=headers) as resp:
            text = await resp.text()
            if resp.status != 200:
                raise RuntimeError(f"LLM HTTP {resp.status}: {text[:300]}")
            data = await resp.json()
    try:
        return str(data["choices"][0]["message"]["content"]).strip()
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(f"LLM 返回格式异常: {text[:300]}") from e


async def chat_with_images(cfg: dict, system: str, user: str, images: list[tuple[bytes, str]],
                           history: list[dict] | None = None) -> str:
    """DeepSeek-flash 原生识图：图片以 base64 data URL 随 user 消息一起发，一次调用完成看图+回答。

    images: [(图片字节, mime类型), ...]
    关掉思考模式，避免 max_tokens 全被 reasoning 吃掉导致 content 为空。
    """
    llm = cfg["llm"]
    if not llm.get("api_key"):
        raise RuntimeError("config.json 里 llm.api_key 还没填")
    base = llm["base_url"].rstrip("/")
    url = base + "/chat/completions" if not base.endswith("/chat/completions") else base
    parts: list[dict] = [{"type": "text", "text": user}]
    for raw, mime in images[:2]:
        parts.append({"type": "image_url", "image_url": {
            "url": f"data:{mime};base64," + base64.b64encode(raw).decode(), "detail": "high"}})
    messages = [{"role": "system", "content": system}]
    if history:
        messages.extend(history[-4:])
    messages.append({"role": "user", "content": parts})
    payload = {
        "model": llm["model"],
        "messages": messages,
        "temperature": 0.5,
        "max_tokens": int(llm.get("max_tokens", 900)),
        "thinking": {"type": "disabled"},
        "stream": False,
    }
    headers = {"Authorization": f"Bearer {llm['api_key']}", "Content-Type": "application/json"}
    timeout = aiohttp.ClientTimeout(total=int(llm.get("timeout", 90)))
    async with aiohttp.ClientSession(timeout=timeout) as sess:
        async with sess.post(url, json=payload, headers=headers) as resp:
            text = await resp.text()
            if resp.status != 200:
                raise RuntimeError(f"LLM HTTP {resp.status}: {text[:300]}")
            data = await resp.json()
    try:
        return str(data["choices"][0]["message"]["content"]).strip()
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(f"LLM 返回格式异常: {text[:300]}") from e
