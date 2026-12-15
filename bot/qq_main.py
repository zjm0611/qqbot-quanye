"""官方 QQ 机器人主程序：群@回复 + 每交易日 15:05 主动复盘。

启动：python -m bot.qq_main --config config.json
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import logging
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

from bot import llm, market
from bot.config import load_config
from bot.memory import ChatMemory
from bot.qq_api import QQApi
from bot.qq_client import QQClient
from bot.qq_events import parse_event as parse_qq_event
from bot.prompt import SkillPrompt

log = logging.getLogger("qqbot")

HELP = "在群里 @我 问体系里的问题：今天是不是退潮、这票是洗盘还是出货、亏了要不要割、首分歧能不能低吸、明天低开怎么办。我能记住最近5轮对话，可以接着追问；说「忘记」就清空重来。每个交易日 15:05 我会发一份复盘。"


class QQBot:
    def __init__(self, cfg: dict, root: Path):
        self.cfg = cfg
        self.root = root
        self.skill = SkillPrompt(root / cfg["bot"]["skill_dir"])
        q = cfg["qq"]
        self.api = QQApi(q["appid"], q["client_secret"], q.get("api_base", "https://api.bot.qq.com"))
        self.client = QQClient(self.api, self.on_event)
        self.allow = {str(x) for x in q.get("allow_groups", [])}
        self.kg_file = root / q.get("known_groups_file", "known_groups.json")
        self.known: set[str] = set()
        if self.kg_file.exists():
            try:
                self.known = set(json.loads(self.kg_file.read_text(encoding="utf-8")))
            except Exception:  # noqa: BLE001
                self.known = set()
        self._last: dict[str, float] = {}
        self._fired: set[str] = set()
        self._running: set[asyncio.Task] = set()
        self.vision_cfg = cfg.get("vision", {})
        self.memory = ChatMemory(max_turns=int(cfg["bot"].get("memory_turns", 5)))

    def _remember_group(self, gid: str) -> None:
        if not gid or gid in self.known:
            return
        self.known.add(gid)
        self.kg_file.write_text(json.dumps(sorted(self.known), ensure_ascii=False, indent=1), encoding="utf-8")
        log.info("记住群 openid: %s（共 %d 个）", gid, len(self.known))

    def _allowed(self, gid: str) -> bool:
        return (not self.allow) or (gid in self.allow)

    async def on_event(self, t: str, d: dict) -> None:
        msg = parse_qq_event(t, d)
        if not msg or msg["kind"] != "group":
            return
        gid = msg["group_openid"]
        if not self._allowed(gid):
            return
        self._remember_group(gid)  # 关键：群友@一次就记住群，之后定时复盘知道往哪发
        text = msg["text"]
        if text in ("帮助", "help", "?", "？"):
            await self._safe_send(gid, HELP, msg["msg_id"])
            return
        if text in ("忘记", "重置", "重新开始", "清空记忆", "clear"):
            self.memory.clear(gid, msg["user_openid"])
            await self._safe_send(gid, "好，我们重新开始，刚才聊的我都忘了。", msg["msg_id"])
            return
        loop = asyncio.get_running_loop()
        now = loop.time()
        if now - self._last.get(gid, -999) < float(self.cfg["bot"]["cooldown_sec"]):
            return
        self._last[gid] = now
        task = asyncio.create_task(self._answer(gid, msg["user_openid"], msg["msg_id"],
                                                text or "在，直接 @我问就行。", msg.get("images") or []))
        self._running.add(task)
        task.add_done_callback(self._running.discard)

    # 命中这些词就联网抓当日大盘数据（用户明确要求机器人能联网查最新行情）
    MARKET_WORDS = ("大盘", "行情", "指数", "上证", "深证", "创业板", "涨停", "跌停", "连板",
                    "情绪", "周期", "今天", "现价", "多少点", "复盘")

    async def _answer(self, gid: str, uid: str, msg_id: str, text: str,
                      images: list[str] | None = None) -> None:
        history = self.memory.get(gid, uid)  # 按群+人隔离的对话历史（最近5轮）
        try:
            sections = [f"用户问：{text or '（只发了图片，请仔细看图并按体系描述你的判断）'}"]
            if images:
                sections.append("用户发来了图片（已附在消息里，请直接看图）。先客观描述你从图里能确认的信息（股票/价格/均线/量能），再按体系的位置决定含义、量价、锚定点等框架判断；看不清的数字不要编，提醒用户自己核对。")
            # 行情数据
            if any(w in text for w in self.MARKET_WORDS) or images:
                snap = await asyncio.to_thread(market.fetch_snapshot_sync)
                data = market.render_snapshot(snap)
                sections.append("系统联网抓取的实时数据（按此回答，不要编造）：\n" + data)
            user_input = "\n\n".join(sections)
            system = self.skill.system_prompt(text + (" 图片 图形 K线" if images else ""))
            if images:
                # DeepSeek flash 原生识图：下载图片后直接随提示词发给模型，一次调用完成看图+按体系回答
                from bot import vision
                tok = await self.api.token()
                imgs = []
                for u in images[:2]:
                    raw = await vision.download_qq_image(u, tok, self.cfg["qq"]["appid"])
                    if raw and len(raw) <= 12 * 1024 * 1024:
                        mime = "image/png" if raw[:8] == b"\x89PNG\r\n\x1a\n" else "image/jpeg"
                        imgs.append((raw, mime))
                if imgs:
                    out = await llm.chat_with_images(self.cfg, system, user_input, imgs, history=history)
                else:
                    out = "图我收到了，但下载没成功，麻烦把股票名和关键数据打出来，我按体系帮你看。"
            else:
                out = await llm.chat(self.cfg, system, user_input, history=history)
            reply = self._finalize(out, int(self.cfg["bot"]["max_reply_chars"]))
            # 写回记忆：存用户原话 + 机器人回答（不带拼装的行情数据，保持历史干净）
            self.memory.append(gid, uid, text, out)
        except Exception as e:  # noqa: BLE001
            log.exception("回答失败: %s", e)
            reply = "脑子短路了一下（模型调用失败），稍后再试。"
        await self._safe_send(gid, reply, msg_id)

    async def _safe_send(self, gid: str, text: str, msg_id: str | None = None) -> None:
        """优先被动回复（带 msg_id，最可靠）；失败则尝试主动发送（受配额）。"""
        try:
            await self.api.send_group(gid, text, msg_id=msg_id)
            return
        except Exception as e:  # noqa: BLE001
            log.warning("被动回复失败(%s)，尝试主动发送", str(e)[:80])
        try:
            await self.api.send_group(gid, text, msg_id=None)
        except Exception as e:  # noqa: BLE001
            log.warning("主动发送也失败(群 %s): %s（主动消息受官方配额限制）", gid, str(e)[:120])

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
                    key = f"{now.date()} {hm}"
                    if key not in self._fired:
                        self._fired.add(key)
                        await self.daily_job(now.date())
                self._fired = {x for x in self._fired if x.startswith(str(now.date()))}
            except Exception:  # noqa: BLE001
                log.exception("定时任务异常")
            await asyncio.sleep(15)

    async def daily_job(self, day: dt.date) -> None:
        if not self.known:
            log.info("没有已知群 openid（还没人@过机器人），跳过复盘推送")
            return
        snap = await asyncio.to_thread(market.fetch_snapshot_sync, day)
        data = market.render_snapshot(snap)
        log.info("行情快照:\n%s", data)
        system = self.skill.system_prompt("每日复盘", force=["daily-review-sop", "emotion-cycle-position"])
        user = (
            f"今天是 {day.isoformat()}，下面是今日收盘数据（缺失项不要编造）：\n{data}\n\n"
            "请按「每日复盘六步法」写一份精简复盘，300~550 字，纯文本分点：\n"
            "1) 先给周期定位结论与三个指标依据；2) 涨停复盘要点；\n"
            "3) 明天要盯什么（2~3 条观察条件）；4) 当前阶段仓位态度。\n"
            "不推荐个股，不说必涨必跌。"
        )
        try:
            out = await llm.chat(self.cfg, system, user)
        except Exception as e:  # noqa: BLE001
            log.exception("复盘生成失败: %s", e)
            out = data + "\n\n（模型调用失败，以上为原始收盘数据。）"
        text = self._finalize(out, int(self.cfg["daily"].get("max_chars", 900)),
                              with_title=f"【{day.month}月{day.day}日 收盘复盘】\n")
        for gid in list(self.known):
            if self._allowed(gid):
                await self._safe_send(gid, text, msg_id=None)  # 主动推送

    def _finalize(self, text: str, limit: int, with_title: str = "") -> str:
        text = (text or "").strip()
        d = self.cfg["bot"].get("disclaimer", "").strip()
        tail = f"\n\n—— {d}" if d and d not in text else ""
        body_limit = max(50, limit - len(with_title) - len(tail))
        if len(text) > body_limit:
            text = text[: body_limit - 1].rstrip() + "…"
        return with_title + text + tail

    async def run(self) -> None:
        sched = asyncio.create_task(self.scheduler())
        try:
            await self.client.run()
        finally:
            sched.cancel()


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
    if not cfg["qq"].get("appid") or not cfg["qq"].get("client_secret"):
        print("警告: config.json 里 qq.appid / qq.client_secret 未填", file=sys.stderr)
    bot = QQBot(cfg, root)
    try:
        asyncio.run(bot.run())
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
