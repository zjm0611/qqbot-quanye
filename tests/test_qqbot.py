# -*- coding: utf-8 -*-
"""官方 QQ 机器人通道纯逻辑单测：python -m unittest tests.test_qqbot -v"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bot.config import load_config  # noqa: E402
from bot.qq_events import parse_event  # noqa: E402


SAMPLE_GROUP = {
    "id": "msg-id-123",
    "group_openid": "GROUP_OPENID_XYZ",
    "content": "<@123456789> 今天是不是退潮了",
    "author": {"member_openid": "USER_OPENID_ABC"},
}


class TestEventParse(unittest.TestCase):
    def test_group_at(self):
        m = parse_event("GROUP_AT_MESSAGE_CREATE", SAMPLE_GROUP)
        self.assertIsNotNone(m)
        self.assertEqual(m["kind"], "group")
        self.assertEqual(m["group_openid"], "GROUP_OPENID_XYZ")
        self.assertEqual(m["msg_id"], "msg-id-123")
        self.assertEqual(m["text"], "今天是不是退潮了")
        self.assertTrue(m["at"])

    def test_group_all_message(self):
        m = parse_event("GROUP_MESSAGE_CREATE", SAMPLE_GROUP)
        self.assertTrue(m["at"] is False)
        self.assertEqual(m["text"], "今天是不是退潮了")

    def test_c2c(self):
        d = {"id": "m2", "content": "在吗", "author": {"user_openid": "OPENID_U1"}}
        m = parse_event("C2C_MESSAGE_CREATE", d)
        self.assertEqual(m["kind"], "c2c")
        self.assertEqual(m["group_openid"], "OPENID_U1")

    def test_unrelated(self):
        self.assertIsNone(parse_event("READY", {}))
        self.assertIsNone(parse_event("GROUP_AT_MESSAGE_CREATE", {}))

    def test_empty_at(self):
        d = dict(SAMPLE_GROUP); d["content"] = "<@123456789>"
        self.assertEqual(parse_event("GROUP_AT_MESSAGE_CREATE", d)["text"], "")


class TestConfig(unittest.TestCase):
    def test_merge_qq_defaults(self):
        import tempfile, json
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "config.json"
            p.write_text(json.dumps({"qq": {"appid": "A", "client_secret": "S"}}), encoding="utf-8")
            cfg = load_config(p)
        self.assertEqual(cfg["channel"], "qqbot")
        self.assertEqual(cfg["qq"]["appid"], "A")
        self.assertEqual(cfg["qq"]["api_base"], "https://api.bot.qq.com")
        self.assertEqual(cfg["daily"]["times"], ["15:05"])


if __name__ == "__main__":
    unittest.main()


class TestImageAttachments(unittest.TestCase):
    def test_group_at_with_image(self):
        d = dict(SAMPLE_GROUP)
        d["attachments"] = [{"content_type": "image/jpeg", "url": "https://cdn/x.jpg", "filename": "k.jpg"}]
        m = parse_event("GROUP_AT_MESSAGE_CREATE", d)
        self.assertEqual(m["images"], ["https://cdn/x.jpg"])

    def test_no_image(self):
        m = parse_event("GROUP_AT_MESSAGE_CREATE", SAMPLE_GROUP)
        self.assertEqual(m["images"], [])

    def test_quote_image(self):
        d = dict(SAMPLE_GROUP)
        d["msg_elements"] = [{"message_type": 103, "attachments": [
            {"content_type": "image/png", "url": "https://cdn/y.png"}]}]
        m = parse_event("GROUP_AT_MESSAGE_CREATE", d)
        self.assertEqual(m["images"], ["https://cdn/y.png"])


class TestChatMemory(unittest.TestCase):
    def setUp(self):
        from bot.memory import ChatMemory
        self.m = ChatMemory(max_turns=5)

    def test_isolation_by_group_and_user(self):
        self.m.append("g1", "u1", "问A", "答A")
        self.m.append("g1", "u2", "问B", "答B")
        self.m.append("g2", "u1", "问C", "答C")
        self.assertEqual(self.m.get("g1", "u1"), [
            {"role": "user", "content": "问A"}, {"role": "assistant", "content": "答A"}])
        self.assertEqual(len(self.m.get("g1", "u2")), 2)
        self.assertEqual(self.m.get("g2", "u1")[0]["content"], "问C")

    def test_window_keeps_last_n(self):
        for i in range(8):
            self.m.append("g", "u", f"问{i}", f"答{i}")
        h = self.m.get("g", "u")
        self.assertEqual(len(h), 10)  # 5 轮 = 10 条
        self.assertEqual(h[0]["content"], "问3")
        self.assertEqual(h[-1]["content"], "答7")

    def test_clear(self):
        self.m.append("g", "u", "问", "答")
        self.m.clear("g", "u")
        self.assertEqual(self.m.get("g", "u"), [])
