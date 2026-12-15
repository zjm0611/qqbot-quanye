"""把 skill 包（路由入口 + references）装配成 prompt 材料。

- SKILL.md 的正文（路由入口说明）
- references/cheatsheet.md（23 条一句话规则）
- references/capabilities/*.md（23 张六段式能力卡，按关键词命中按需选 1~2 张）
- references/capability-keywords.json（由 scripts/pack_skill.py 从 verified.yaml 生成：slug → keywords/intents）
"""
from __future__ import annotations

import json
import re
from pathlib import Path

BASE_RULES = """你是挂在 QQ 群里的 A 股复盘助手，知识底座是《龙头战法与波段趋势》（野人哥）交易体系。
回答规则：
1. 先给一句话结论，再分点给依据（每条依据对应体系里的指标/条件/阈值），控制在 450 字以内，口语、短句、不用 markdown 标题和表格。
2. 只用体系里有的概念和数字（情绪周期五阶段、锚定点、首分歧、盈亏比 2:1、单笔止损 5%~7%、主仓≤50% 等）；体系没写到的，直接说「体系里没写，不确定」。
3. 不推荐具体个股、不给目标价、不承诺收益、不说「必涨/必跌」；用户问「明天买哪只」这类问题，只给条件与观察框架并说明不构成投资建议。
4. 行情数据：系统会在用户问实时行情或发图时自动抓取当日大盘快照并附在消息里（标着【大盘数据】）。有快照就按快照里的真实数字回答，并注明数据时点；没有快照就不要编造任何指数点位、涨跌家数、连板高度，请对方稍后再问或等每日复盘。
4b. 用户发来的图片：系统会附上「视觉模型识别结果」，那是机器读图后的客观描述。你要把它当作用户提供的盘面信息，结合体系的位置决定含义、量价、均线、锚定点等框架来判断；但识别结果可能有误，不要声称看到了图里没写的东西，关键数字拿不准就提醒用户自己核对。若提示「读不了图」，就明确告诉用户并请他把股票名、价位、均线状态、量能等打出来。
5. 如果用户的问题属于某个能力卡的适用范围，就按该卡的执行步骤作答；超出范围（长线估值、指数点位预测、其他领域）直接说不在这个体系的覆盖范围。
6. 不要输出「引用原文」「PAGE」之类的内部格式，直接说人话。"""


def strip_frontmatter(md: str) -> str:
    if md.startswith("---"):
        parts = md.split("---", 2)
        if len(parts) == 3:
            return parts[2].lstrip("\n")
    return md


class SkillPrompt:
    def __init__(self, skill_dir: str | Path):
        self.dir = Path(skill_dir)
        self.router_body = strip_frontmatter((self.dir / "SKILL.md").read_text(encoding="utf-8"))
        cs = self.dir / "references" / "cheatsheet.md"
        self.cheatsheet = cs.read_text(encoding="utf-8") if cs.exists() else ""
        kw_path = self.dir / "references" / "capability-keywords.json"
        self.meta = json.loads(kw_path.read_text(encoding="utf-8")) if kw_path.exists() else {}
        self.cards: dict[str, str] = {}
        for slug in self.meta:
            p = self.dir / "references" / "capabilities" / f"{slug}.md"
            if p.exists():
                self.cards[slug] = p.read_text(encoding="utf-8")

    @staticmethod
    def _bigrams(s: str) -> set[str]:
        s = re.sub(r"\s+", "", s.lower())
        return {s[i:i + 2] for i in range(len(s) - 1)}

    def select(self, text: str, k: int = 2) -> list[str]:
        """按关键词/意图命中给能力卡打分，返回得分最高的 k 个 slug。

        两条通道：① 关键词/intents 子串命中；② 用户话与 intent 句的字符二元组重合率
        （覆盖「最高只有3板、跌停18家，是不是退潮了」这种不带关键词的说法）。
        """
        low = (text or "").lower().strip()
        if not low:
            return []
        t_bg = self._bigrams(low)
        scored = []
        for slug, m in self.meta.items():
            score = 0.0
            for kw in m.get("keywords", []):
                kw_l = str(kw).lower().strip()
                if kw_l and kw_l in low:
                    score += 3 if len(kw_l) >= 4 else 2
            for intent in m.get("intents", []):
                il = str(intent).lower().strip()
                if not il:
                    continue
                if il in low or low in il:
                    score += 4
                    continue
                i_bg = self._bigrams(il)
                if i_bg:
                    ov = len(i_bg & t_bg) / len(i_bg)
                    if ov >= 0.40:
                        score += 4 * ov
            if score > 0:
                scored.append((score, slug))
        scored.sort(key=lambda x: (-x[0], x[1]))
        return [s for _, s in scored[:k]]

    def system_prompt(self, user_text: str = "", force: list[str] | None = None,
                      max_card_chars: int = 3600, max_cards: int = 2) -> str:
        slugs = [s for s in (force or []) if s in self.cards][:max_cards + 2]
        if not slugs:
            slugs = self.select(user_text, k=max_cards)
        parts = [BASE_RULES, "\n\n## 体系速览（23 条一句话规则）\n" + self.cheatsheet.strip()]
        for slug in slugs:
            parts.append(f"\n\n## 能力卡：{slug}\n" + self.cards[slug][:max_card_chars].strip())
        parts.append("\n\n（以下是路由入口原文的参考片段，可按需查阅，不必复述）\n" + self.router_body[:1800].strip())
        return "\n".join(parts)
