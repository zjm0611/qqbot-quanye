# -*- coding: utf-8 -*-
"""图片识别：火山方舟 Doubao-Seed 视觉模型 + QQ 附件下载。

流程：QQ 事件 attachments[].url → 带 QQBot token 下载 → base64 → 视觉模型描述
返回一段中文图像描述，供主体提示词一起交给文本模型作答。
"""
from __future__ import annotations

import base64
import logging

import aiohttp

log = logging.getLogger("vision")

VISION_PROMPT = """你是一个 A 股技术分析助手。请仔细观察这张股票行情截图，客观描述你能确认的信息，不要编造：
1. 股票名称或代码（如果图上能看到）
2. 当前价格、涨跌幅（如果能读到）
3. K 线形态与位置（底部/主升/高位，是否突破、回踩、横盘）
4. 均线状态（多头/空头排列、是否粘合、价格与 5/10/20 日线关系）
5. 成交量变化（放量/缩量/地量）
6. 技术指标（MACD/KDJ 等，如果图上能看到）
只描述能确认的，看不清的写「图中无法辨认」。最后用一句话给出「按位置看是吸筹/洗盘/拉升/出货哪个阶段」的初步判断。简洁，300 字以内。"""


async def download_qq_image(url: str, bot_token: str, appid: str, timeout: int = 20) -> bytes | None:
    """下载 QQ 附件图片，带鉴权；失败时再试无鉴权（部分 CDN 公开）。"""
    url = url if url.startswith("http") else "https://" + url
    headers = {"Authorization": f"QQBot {bot_token}", "X-Union-Appid": str(appid)}
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=timeout)) as s:
        async with s.get(url, headers=headers) as r:
            if r.status == 200:
                return await r.read()
            log.warning("图片带鉴权下载失败 status=%s，尝试无鉴权", r.status)
        async with s.get(url) as r:
            if r.status == 200:
                return await r.read()
    return None


async def describe_image(image_bytes: bytes, cfg: dict) -> str:
    """调用火山方舟视觉模型，返回图像描述文本。"""
    v = cfg.get("vision", {})
    key = v.get("api_key", "")
    if not key:
        return "(未配置视觉模型 Key)"
    model = v.get("model", "doubao-seed-2-1-lite-260915")
    base = v.get("base_url", "https://ark.cn-beijing.volces.com/api/v3").rstrip("/")
    mime = "image/jpeg"
    if image_bytes[:8] == b"\x89PNG\r\n\x1a\n":
        mime = "image/png"
    b64 = base64.b64encode(image_bytes).decode()
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": VISION_PROMPT},
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
        ]}],
        "max_tokens": 600,
    }
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=v.get("timeout", 60))) as s:
        async with s.post(base + "/chat/completions", json=payload,
                          headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"}) as r:
            data = await r.json(content_type=None)
    if "error" in data:
        raise RuntimeError(f"视觉模型错误: {data['error']}")
    return str(data["choices"][0]["message"]["content"]).strip()
