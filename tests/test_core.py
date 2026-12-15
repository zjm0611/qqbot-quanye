# -*- coding: utf-8 -*-
"""本地自测：不依赖网络与 QQ，只测纯逻辑。运行：python -m unittest tests.test_core -v"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bot.events import parse_group_message  # noqa: E402
from bot.main import Bot  # noqa: E402
from bot.market import render_snapshot  # noqa: E402
from bot.prompt import SkillPrompt  # noqa: E402

SKILL_DIR = ROOT / "skills" / "quanye-yeren"


class TestEvents(unittest.TestCase):
    def test_array_message_at_me(self):
        ev = {"post_type": "message", "message_type": "group", "self_id": 10001, "group_id": 555, "user_id": 777,
              "message_id": 1, "message": [
                  {"type": "at", "data": {"qq": "10001"}},
                  {"type": "text", "data": {"text": " 今天是不是退潮了"}}]}
        m = parse_group_message(ev)
        self.assertTrue(m["self_at"])
        self.assertEqual(m["text"], "今天是不是退潮了")
        self.assertEqual(m["group_id"], 555)

    def test_array_message_not_at(self):
        ev = {"post_type": "message", "message_type": "group", "self_id": 10001, "group_id": 555, "user_id": 777,
              "message_id": 1, "message": [{"type": "text", "data": {"text": "闲聊"}}]}
        self.assertFalse(parse_group_message(ev)["self_at"])

    def test_cq_string(self):
        ev = {"post_type": "message", "message_type": "group", "self_id": 10001, "group_id": 555, "user_id": 777,
              "message_id": 1, "message": "[CQ:at,qq=10001] 帮我复盘今天"}
        m = parse_group_message(ev)
        self.assertTrue(m["self_at"])
        self.assertEqual(m["text"], "帮我复盘今天")

    def test_non_group(self):
        self.assertIsNone(parse_group_message({"post_type": "message", "message_type": "private", "self_id": 1}))


class TestPrompt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sp = SkillPrompt(SKILL_DIR)

    def test_pack_exists(self):
        self.assertEqual(len(self.sp.cards), 23)
        self.assertTrue(self.sp.cheatsheet.strip())
        self.assertTrue(self.sp.router_body.startswith("#"))

    def test_select_cycle(self):
        got = self.sp.select("今天收盘最高只有3板，跌停18家，是不是退潮了，明天能不能进场")
        self.assertIn("emotion-cycle-position", got)

    def test_select_wash(self):
        got = self.sp.select("今天这只票大跌8%放量，是洗盘还是出货")
        self.assertIn("wash-vs-distribution", got)

    def test_select_stop(self):
        got = self.sp.select("亏了8%了，要不要割")
        self.assertIn("stop-loss-defense", got)

    def test_select_none(self):
        self.assertEqual(self.sp.select("帮我写一个爬虫脚本统计天气"), [])

    def test_system_prompt_shape(self):
        sysp = self.sp.system_prompt("亏了8%了，要不要割")
        self.assertIn("不构成投资建议", sysp)
        self.assertIn("能力卡：stop-loss-defense", sysp)
        self.assertIn("23 条一句话规则", sysp)
        # 不应把 23 张卡全部塞进去
        self.assertLess(sysp.count("## 能力卡："), 4)
        self.assertLess(len(sysp), 12000)

    def test_force_cards_for_review(self):
        sysp = self.sp.system_prompt("每日复盘", force=["daily-review-sop", "emotion-cycle-position"])
        self.assertIn("能力卡：daily-review-sop", sysp)
        self.assertIn("能力卡：emotion-cycle-position", sysp)


class TestMarket(unittest.TestCase):
    def test_render_full(self):
        snap = {"date": "2026-12-15",
                "indices": [{"code": "000001", "name": "上证指数", "price": 3368.2, "pct": 0.52, "amount": 4.2e11}],
                "up": 3200, "down": 1800, "flat": 120, "limit_up": 45, "limit_down": 12,
                "max_board": 5, "boards": {2: 20, 3: 6, 4: 2, 5: 1}, "turnover_text": "8200 亿", "errors": []}
        t = render_snapshot(snap)
        self.assertIn("上证指数 3368.20（+0.52%）", t)
        self.assertIn("涨停 45 家", t)
        self.assertIn("最高连板 5 板", t)
        self.assertIn("4连板 2 家", t)

    def test_render_missing(self):
        snap = {"date": "2026-12-15", "indices": [], "up": None, "down": None, "flat": None, "limit_up": None,
                "limit_down": None, "max_board": None, "boards": {}, "turnover_text": None,
                "errors": ["涨停池: timeout"]}
        t = render_snapshot(snap)
        self.assertIn("数据缺失", t)
        self.assertIn("不要编造", t)


class TestFinalize(unittest.TestCase):
    def test_disclaimer_and_limit(self):
        bot = object.__new__(Bot)
        bot.cfg = {"bot": {"disclaimer": "以上为交易体系学习讨论，不构成投资建议。"}}
        out = bot._finalize("结论：" + "很长的内容" * 100, 300)
        self.assertIn("不构成投资建议", out)
        self.assertLessEqual(len(out), 310)

    def test_title_and_no_dup_disclaimer(self):
        bot = object.__new__(Bot)
        bot.cfg = {"bot": {"disclaimer": "不构成投资建议。"}}
        out = bot._finalize("复盘正文", 900, with_title="【12月15日 收盘复盘】\n")
        self.assertTrue(out.startswith("【12月15日 收盘复盘】\n"))
        self.assertEqual(out.count("不构成投资建议"), 1)


if __name__ == "__main__":
    unittest.main()
