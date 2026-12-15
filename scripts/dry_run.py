# -*- coding: utf-8 -*-
"""不连 QQ 的干跑脚本：验证模型与提示词装配是否正常。

用法：
  python scripts/dry_run.py --text "今天收盘最高只有3板，跌停18家，是不是退潮了"
  python scripts/dry_run.py --daily          # 抓真实行情并生成一份复盘（只打印，不发送）
"""
from __future__ import annotations

import argparse
import asyncio
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bot import llm, market  # noqa: E402
from bot.config import load_config  # noqa: E402
from bot.prompt import SkillPrompt  # noqa: E402


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--text", default="")
    ap.add_argument("--daily", action="store_true")
    args = ap.parse_args()
    cfg = load_config(ROOT / args.config)
    sp = SkillPrompt(ROOT / cfg["bot"]["skill_dir"])

    if args.daily:
        snap = market.fetch_snapshot_sync()
        data = market.render_snapshot(snap)
        print("---- 行情快照 ----\n" + data + "\n------------------")
        system = sp.system_prompt("每日复盘", force=["daily-review-sop", "emotion-cycle-position"])
        user = (
            f"下面是今日收盘数据（缺失项不要编造）：\n{data}\n\n"
            "请按「每日复盘六步法」给群友写一份精简复盘，300~550 字，纯文本、分点；不推荐个股，不说必涨必跌。"
        )
        out = await llm.chat(cfg, system, user)
        print("\n---- 模型输出 ----\n" + out)
        return 0

    text = args.text.strip()
    if not text:
        print("请用 --text 或 --daily")
        return 2
    cards = sp.select(text)
    print("命中能力卡:", cards or "（无，走通用提示）")
    system = sp.system_prompt(text)
    out = await llm.chat(cfg, system, text)
    print("\n---- 模型输出 ----\n" + out + "\n\n—— " + cfg["bot"].get("disclaimer", ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
