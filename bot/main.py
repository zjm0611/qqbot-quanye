"""入口：连接 OneBot（NapCat 正向 WS），处理群 @ 消息，并定时发收盘复盘。

启动：python -m bot.main [--config config.json]
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import logging
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

from bot import llm, market
from bot.config import load_config
from bot.events import parse_group_message
from bot.onebot import OneBot
from bot.prompt import SkillPrompt

log = logging.getLogger("bot")

HELP_TEXT = "在群里 @我 问体系里的问题就行，比如：今天是不是退潮、这票是洗盘还是出货、亏了要不要割、首分歧能不能低吸、明天低开怎么办。每天收盘后 15:05 我会发一份复盘。"


class Bot:
    def __init__(self, cfg: dict, root: Path):
        self.cfg = cfg
        self.root = root
        self.skill = SkillPrompt(root / cfg["bot"]["skill_dir"])
        self.ob: OneBot | None = None
        self._last_reply: dict[int, float] = {}
        self._fired: set[str] = set()
        self._running: set[asyncio.Task] = set()

    # ---------- 生命周期 ----------
    async def run(self) -> None:
        loop = asyncio.get_running_loop()
        self.ob = OneBot(self.cfg["onebot"]["ws_url"], self.cfg["onebot"].get("access_token", ""))
        self.ob.on_event = self.on_event
        sched = loop.create_task(self.scheduler())
        try:
            await self.ob.run()
        finally:
            sched.cancel()

    # ---------- 消息 ----------
    async def on_event(self, event: dict) -> None:
        msg = parse_group_message(event)
        if msg is None or not msg["self_at"]:
            return
        allowed = self.cfg["bot"]["groups"]
        if allowed and msg["group_id"] not in allowed:
            return
        text = msg["text"]
        if text in ("帮助", "help", "?", "？"):
            await self._safe_send(msg["group_id"], HELP_TEXT, at=msg["user_id"])
            return
        # 冷却：同一人同一群 8 秒内只回一次
        now = asyncio.get_running_loop().time()
        key = msg["group_id"]
        if now - self._last_reply.get(key, -999) < float(self.cfg["bot"]["cooldown_sec"]):
            return
        self._last_reply[key] = now
        task = asyncio.create_task(self.answer_and_reply(msg, text))
        self._running.add(task)
        task.add_done_callback(self._running.discard)

    async def answer_and_reply(self, msg: dict, text: str) -> None:
        try:
            if not text:
                answer = "在，直接 @我问就行。"
            else:
                answer = await self.answer(text)
            await self._safe_send(msg["group_id"], answer, at=msg["user_id"])
        except Exception as e:  # noqa: BLE001
            log.exception("回答失败: %s", e)
            await self._safe_send(msg["group_id"], "脑子短路了一下（模型调用失败），稍后再试。", at=msg["user_id"])

    async def answer(self, text: str) -> str:
        system = self.skill.system_prompt(text)
        out = await llm.chat(self.cfg, system, text)
        return self._finalize(out, int(self.cfg["bot"]["max_reply_chars"]))

    # ---------- 每日复盘 ----------
    async def scheduler(self) -> None:
        daily = self.cfg["daily"]
        if not daily.get("enabled", True):
            return
        tz = ZoneInfo(daily.get("timezone", "Asia/Shanghai"))
        while True:
            try:
                now = dt.datetime.now(tz)
                hm = now.strftime("%H:%M")
                if hm in daily.get("times", []) and now.weekday() < 5:
                    k = f"{now.date()} {hm}"
                    if k not in self._fired:
                        self._fired.add(k)
                        await self.daily_job(now.date())
                self._fired = {x for x in self._fired if x.startswith(str(now.date()))}
            except Exception:  # noqa: BLE001
                log.exception("定时任务异常")
            await asyncio.sleep(15)

    async def daily_job(self, day: dt.date) -> None:
        log.info("开始生成每日复盘 %s", day)
        snap = await asyncio.to_thread(market.fetch_snapshot_sync, day)
        data_text = market.render_snapshot(snap)
        log.info("行情快照:\n%s", data_text)
        system = self.skill.system_prompt("每日复盘", force=["daily-review-sop", "emotion-cycle-position"])
        user = (
            f"今天是 {day.isoformat()}，下面是今日收盘数据（缺失项不要编造）：\n{data_text}\n\n"
            "请按「每日复盘六步法」给群友写一份精简复盘，300~550 字，纯文本、分点、不用 markdown 标题：\n"
            "1) 周期定位：先给结论（冰点/启动/主升/高潮/退潮，或数据不足无法判定），再列三个指标依据；\n"
            "2) 涨停复盘要点：从数据能看出的连板高度、涨停/跌停对比；数据不足就说看不到明细；\n"
            "3) 明天要盯什么：用体系语言给 2~3 条观察条件（如三把尺子、次日的验证点）；\n"
            "4) 风险提示：当前阶段按体系应该是什么仓位态度。\n"
            "不要推荐个股，不要出现「必涨必跌」。"
        )
        try:
            out = await llm.chat(self.cfg, system, user)
        except Exception as e:  # noqa: BLE001
            log.exception("复盘生成失败: %s", e)
            out = data_text + "\n\n（模型调用失败，以上是原始收盘数据。）"
        text = self._finalize(out, int(self.cfg["daily"].get("max_chars", 900)), with_title=f"【{day.month}月{day.day}日 收盘复盘】\n", disclaimer=True)
        for gid in self.cfg["bot"]["groups"]:
            if gid:
                await self._safe_send(gid, text, at=None)

    # ---------- 工具 ----------
    def _finalize(self, text: str, limit: int, with_title: str = "", disclaimer: bool = True) -> str:
        """先给标题和免责声明留位置，再截正文，避免截断把声明剪掉。"""
        text = (text or "").strip()
        d = self.cfg["bot"].get("disclaimer", "").strip() if disclaimer else ""
        tail = f"\n\n—— {d}" if d and d not in text else ""
        body_limit = max(50, limit - len(with_title) - len(tail))
        if len(text) > body_limit:
            text = text[: body_limit - 1].rstrip() + "…"
        return with_title + text + tail

    async def _safe_send(self, group_id: int, text: str, at: int | None = None) -> None:
        if self.ob is None:
            return
        try:
            await self.ob.send_group_text(group_id, text, at_qq=at)
        except Exception as e:  # noqa: BLE001
            log.warning("发送失败 group=%s: %s", group_id, e)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.json")
    args = ap.parse_args()
    root = Path(__file__).resolve().parent.parent
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    try:
        cfg = load_config(root / args.config)
    except Exception as e:  # noqa: BLE001
        print(f"配置加载失败: {e}", file=sys.stderr)
        return 2
    if not cfg["llm"].get("api_key"):
        print("警告：config.json 的 llm.api_key 为空，@ 回复会失败", file=sys.stderr)
    bot = Bot(cfg, root)
    try:
        asyncio.run(bot.run())
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
