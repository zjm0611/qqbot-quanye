# -*- coding: utf-8 -*-
"""群聊对话记忆：按 (群, 人) 隔离，内存滑动窗口，最近 N 轮。进程重启即清空。

保险：
- 每个会话最多 max_turns 轮
- 全局最多 max_sessions 个会话，超出淘汰最久没说话的
- 单个会话超过 ttl_sec 秒没动静，自动清掉（默认 24 小时）
"""
from __future__ import annotations

import time


class ChatMemory:
    def __init__(self, max_turns: int = 5, max_sessions: int = 500, ttl_sec: int = 86400):
        self.max_turns = max_turns
        self.max_sessions = max_sessions
        self.ttl_sec = ttl_sec
        # key -> {"msgs": [...], "ts": 最后互动时间}
        self._data: dict[tuple[str, str], dict] = {}

    @staticmethod
    def key(gid: str, uid: str) -> tuple[str, str]:
        return (str(gid), str(uid))

    def _expire(self, now: float) -> None:
        """清掉超时会话。"""
        dead = [k for k, v in self._data.items() if now - v["ts"] > self.ttl_sec]
        for k in dead:
            del self._data[k]

    def get(self, gid: str, uid: str) -> list[dict]:
        """返回该会话的历史 message 列表，最多 2*max_turns 条。"""
        k = self.key(gid, uid)
        v = self._data.get(k)
        if not v:
            return []
        if time.time() - v["ts"] > self.ttl_sec:
            del self._data[k]
            return []
        return list(v["msgs"])

    def append(self, gid: str, uid: str, user_text: str, assistant_text: str) -> None:
        """把一轮问答追加进历史，超出窗口则丢最旧的；会话数超限则淘汰最旧的。"""
        now = time.time()
        self._expire(now)
        k = self.key(gid, uid)
        v = self._data.setdefault(k, {"msgs": [], "ts": now})
        v["ts"] = now
        v["msgs"].append({"role": "user", "content": user_text})
        v["msgs"].append({"role": "assistant", "content": assistant_text})
        limit = self.max_turns * 2
        if len(v["msgs"]) > limit:
            del v["msgs"][:-limit]
        if len(self._data) > self.max_sessions:
            oldest = min(self._data, key=lambda x: self._data[x]["ts"])
            del self._data[oldest]

    def clear(self, gid: str, uid: str) -> None:
        self._data.pop(self.key(gid, uid), None)

    def size(self) -> int:
        return len(self._data)
