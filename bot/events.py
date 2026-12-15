"""OneBot v11 事件解析（纯函数，便于单测）。"""
from __future__ import annotations

import re

CQ_RE = re.compile(r"\[CQ:([a-zA-Z_]+)((?:,[^\]]*)?)\]")


def _cq_unescape(s: str) -> str:
    return (s.replace("&#91;", "[").replace("&#93;", "]")
             .replace("&#44;", ",").replace("&amp;", "&"))


def parse_group_message(event: dict) -> dict | None:
    """从 OneBot 事件中提取群聊消息；非群消息返回 None。

    返回 {group_id, user_id, message_id, self_id, self_at, text, raw}
    """
    if event.get("post_type") != "message" or event.get("message_type") != "group":
        return None
    self_id = str(event.get("self_id", ""))
    msg = event.get("message")
    texts: list[str] = []
    at_me = False
    if isinstance(msg, list):
        for seg in msg:
            if not isinstance(seg, dict):
                continue
            typ = seg.get("type")
            data = seg.get("data") or {}
            if typ == "at":
                if str(data.get("qq")) == self_id:
                    at_me = True
            elif typ == "text":
                texts.append(str(data.get("text", "")))
    else:
        raw = str(msg or "")
        for m in CQ_RE.finditer(raw):
            if m.group(1) == "at" and f"qq={self_id}" in m.group(2):
                at_me = True
        texts.append(_cq_unescape(CQ_RE.sub("", raw)))
    text = "".join(texts).strip()
    return {
        "group_id": int(event.get("group_id", 0)),
        "user_id": int(event.get("user_id", 0)),
        "message_id": event.get("message_id"),
        "self_id": self_id,
        "self_at": at_me,
        "text": text,
        "raw": msg,
    }
