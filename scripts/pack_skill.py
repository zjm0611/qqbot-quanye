# -*- coding: utf-8 -*-
"""把已安装的 quanye-yeren 路由入口 skill 打包进 qq-bot/skills/，并生成关键词索引。

来源：G:/WorkBuddy/skills/quanye-yeren（路由入口，23 张能力卡）
索引来源：books/quanye-yeren/.cangjie/capabilities/verified.yaml 的 keywords / intents
用法：python scripts/pack_skill.py
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent          # qq-bot/
WS = ROOT.parent                                        # 工作区
SRC_SKILL = Path(r"G:/WorkBuddy/skills/quanye-yeren")
BUNDLE = WS / "books/quanye-yeren/.cangjie/capabilities/verified.yaml"


# 口语替代表达（用户群里不会照着能力卡措辞讲话）
EXTRA = {
    "emotion-cycle-position": ["退潮", "冰点", "周期", "连板", "跌停", "涨停", "情绪", "能不能做", "几成仓", "主升", "高潮"],
    "wash-vs-distribution": ["洗盘", "出货", "承接", "震仓", "派发", "低吸", "接盘", "震出"],
    "stop-loss-defense": ["止损", "割", "破位", "炸板", "回撤", "浮亏", "浮盈", "拿不住", "要不要走", "移动保本", "亏了"],
    "first-divergence-buy": ["首分歧", "分歧", "爆量", "烂板", "开板", "低吸", "接不接", "尾盘"],
    "weak-to-strong-confirm": ["弱转强", "强转弱", "竞价", "高开", "低开", "烂板", "承接", "该强不强"],
    "mainline-five-step": ["主线", "板块", "新题材", "中军", "一日游", "题材"],
    "true-leader-identification": ["龙头", "空间龙", "连板", "真龙头", "龙头阶段", "谁是龙头"],
    "daily-review-sop": ["复盘", "预案", "明日", "记录", "模板", "今天盘面"],
    "role-triage": ["中军", "补涨", "穿越", "老龙头", "跟风", "角色"],
    "swing-entry-funnel": ["波段", "回踩", "20日线", "均线", "B点", "买点", "能不能做波段"],
    "breakout-quality-check": ["突破", "假突破", "箱体", "诱多", "真突破"],
    "risk-reward-math": ["盈亏比", "期望值", "胜率", "回本", "凯利", "划不划算", "值不值得"],
    "position-pyramid": ["仓位", "几成", "加仓", "补仓", "满仓", "下多少"],
    "expectation-management": ["预期", "预案", "低开", "盘前", "超预期", "不及预期"],
    "setup-checklist-gate": ["能不能买", "开仓", "能不能上", "能不能进", "闸门"],
    "theme-height-score": ["题材", "高度", "消息级别", "能不能追", "一日游"],
    "volume-price-grid": ["量价", "地量", "倍量", "放量滞涨", "缩量", "背离"],
    "kline-footprint-inference": ["k线", "K线", "脚印", "谁在买", "利好", "消息", "反推"],
    "position-determines-meaning": ["吸筹", "出货", "位置", "主力", "阶段", "派发"],
    "quant-ai-boundary": ["AI", "量化", "收割区", "秒板", "选股", "工具"],
    "strategy-failure-attribution": ["战法", "失效", "连亏", "归因", "换方法"],
    "intuition-vs-emotion": ["盘感", "情绪", "手痒", "冲动", "心态"],
    "error-triage-matrix": ["错在哪", "卖飞", "买错", "卖错", "纠错", "节奏错", "系统错"],
}


def main() -> None:
    dst = ROOT / "skills" / "quanye-yeren"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(SRC_SKILL, dst)
    bundle = yaml.safe_load(BUNDLE.read_text(encoding="utf-8"))
    meta = {}
    for c in bundle["capabilities"]:
        meta[c["slug"]] = {
            "title": c["title"],
            "one_liner": c["one_liner"],
            "keywords": list(dict.fromkeys(list(c.get("keywords", [])) + EXTRA.get(c["slug"], []))),
            "intents": c.get("intents", []),
            "destination": c.get("promotion", {}).get("destination", "router"),
        }
    out = dst / "references" / "capability-keywords.json"
    out.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    cards = list((dst / "references" / "capabilities").glob("*.md"))
    print(f"已打包 skill：{dst}（{len(cards)} 张卡，索引 {len(meta)} 条）")


if __name__ == "__main__":
    main()
