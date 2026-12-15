"""官方 QQ 机器人事件解析（纯函数，便于单测）。

群@事件 GROUP_AT_MESSAGE_CREATE:
  d.id = msg_id（被动回复用）
  d.group_openid = 群 openid
  d.author.member_openid = 发消息的人
  d.content = 文本，@机器人形如 <@{bot_openid}>
私聊 C2C_MESSAGE_CREATE: d.id, d.author.user_openid, d.content
"""
from __future__ import annotations

import re

AT_RE = re.compile(r"<@[^\>]+>\s*")


def parse_event(t: str, d: dict) -> dict | None:
    """返回统一结构 {kind, group_openid, user_openid, msg_id, text}，不处理则 None。"""
    if not isinstance(d, dict):
        return None
    msg_id = str(d.get("id", ""))
    content = str(d.get("content", "") or "")
    text = AT_RE.sub("", content).strip()
    # 图片附件：content_type 以 image/ 开头，取 url
    images = [str(a.get("url", "")) for a in (d.get("attachments") or [])
              if isinstance(a, dict) and str(a.get("content_type", "")).startswith("image/") and a.get("url")]
    # 引用消息里的图片（msg_elements 递归里的 attachments）
    for el in d.get("msg_elements") or []:
        if not isinstance(el, dict):
            continue
        for a in el.get("attachments") or []:
            if isinstance(a, dict) and str(a.get("content_type", "")).startswith("image/") and a.get("url"):
                images.append(str(a["url"]))
    if t in ("GROUP_AT_MESSAGE_CREATE", "GROUP_MESSAGE_CREATE"):
        gid = d.get("group_openid")
        author = d.get("author") or {}
        uid = author.get("member_openid", "")
        if not gid:
            return None
        return {"kind": "group", "group_openid": str(gid), "user_openid": str(uid),
                "msg_id": msg_id, "text": text, "at": t == "GROUP_AT_MESSAGE_CREATE", "images": images}
    if t == "C2C_MESSAGE_CREATE":
        author = d.get("author") or {}
        uid = author.get("user_openid", "")
        if not uid:
            return None
        return {"kind": "c2c", "group_openid": str(uid), "user_openid": str(uid),
                "msg_id": msg_id, "text": text, "at": True, "images": images}
    return None
