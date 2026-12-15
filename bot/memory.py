# -*- coding: utf-8 -*-
"""群聊对话记忆：按 (群, 人) 隔离，内存滑动窗口，最近 N 轮。进程重启即清空。"""
from __future__ import annotations

import time


class ChatMemory:
    def __init__(self, max_turns: int = 5):
        self.max_turns = max_turns
        self._data: dict[tuple[str, str], list[dict]] = {}

    @staticmethod
    def key(gid: str, uid: str) -> tuple[str, str]:
        return (str(gid), str(uid))

    def get(self, gid: str, uid: str) -> list[dict]:
        """返回该会话的历史 message 列表（role/content 结构），最多 2*max_turns 条。"""
        return list(self._data.get(self.key(gid, uid), []))

    def append(self, gid: str, uid: str, user_text: str, assistant_text: str) -> None:
        """把一轮问答追加进历史，超出窗口则丢最旧的。"""
        k = self.key(gid, uid)
        msgs = self._data.setdefault(k, [])
        msgs.append({"role": "user", "content": user_text})
        msgs.append({"role": "assistant", "content": assistant_text})
        limit = self.max_turns * 2
        if len(msgs) > limit:
            del msgs[:-limit]

    def clear(self, gid: str, uid: str) -> None:
        self._data.pop(self.key(gid, uid), None)

    def size(self) -> int:
        return len(self._data)
