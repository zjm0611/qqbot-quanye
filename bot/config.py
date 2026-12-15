"""加载 config.json（config.example.json 为模板）。"""
from __future__ import annotations

import copy
import json
from pathlib import Path

DEFAULTS = {
    "channel": "qqbot",  # qqbot=官方机器人（默认） / onebot=NapCat（旧）
    "qq": {"appid": "", "client_secret": "", "api_base": "https://api.bot.qq.com",
           "allow_groups": [], "known_groups_file": "known_groups.json"},
    "onebot": {"ws_url": "ws://127.0.0.1:3001", "access_token": ""},
    "llm": {"base_url": "https://api.deepseek.com/v1", "api_key": "", "model": "deepseek-chat",
            "timeout": 60, "max_tokens": 900},
    "vision": {"enabled": False, "api_key": "", "model": "doubao-seed-2-1-lite-260915",
               "base_url": "https://ark.cn-beijing.volces.com/api/v3", "timeout": 60},
    "bot": {"groups": [0], "cooldown_sec": 8, "max_reply_chars": 800,
            "skill_dir": "skills/quanye-yeren",
            "disclaimer": "以上为交易体系学习讨论，不构成投资建议。"},
    "daily": {"enabled": True, "times": ["15:05"], "timezone": "Asia/Shanghai", "max_chars": 900},
}


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(path: str | Path) -> dict:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"找不到配置文件 {p}，请从 config.example.json 复制一份改名为 config.json")
    user = json.loads(p.read_text(encoding="utf-8"))
    cfg = _merge(DEFAULTS, user)
    # 兼容 groups 为单个 int
    g = cfg["bot"]["groups"]
    if isinstance(g, int):
        cfg["bot"]["groups"] = [g]
    return cfg
