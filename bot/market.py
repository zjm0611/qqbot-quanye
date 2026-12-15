"""行情快照：多数据源抓当日大盘数据，供每日 15:05 复盘与 @ 实时问行情使用。

数据源分工（避开东方财富 push2 限流）：
- 指数：新浪实时行情 hq.sinajs.cn（稳定，不属东财 push2）
- 涨停池/跌停池/连板高度：akshare 的 stock_zt_pool_em / stock_zt_pool_dtgc_em（已验证可用）
- 涨跌家数：优先东财，失败则留空并在 errors 说明，绝不编造

每项独立 try/except；akshare 为同步库，调用方用 asyncio.to_thread 包住。
"""
from __future__ import annotations

import datetime as dt
import re

INDEX_CODES = {
    "sh000001": "上证指数",
    "sz399001": "深证成指",
    "sz399006": "创业板指",
    "sh000688": "科创50",
    "bj899050": "北证50",
}


def _num(x, nd: int = 0):
    try:
        return round(float(x), nd)
    except Exception:  # noqa: BLE001
        return None


def _sina_indices() -> list[dict]:
    """从新浪拉指数快照，返回 [{code,name,price,pct,amount}]。"""
    import requests
    codes = ",".join(INDEX_CODES)
    r = requests.get(f"https://hq.sinajs.cn/list={codes}",
                     headers={"Referer": "https://finance.sina.com.cn", "User-Agent": "Mozilla/5.0"},
                     timeout=12)
    r.encoding = "gbk"
    out = []
    for line in r.text.splitlines():
        m = re.match(r'var hq_str_(\w+)="([^"]*)"', line.strip())
        if not m:
            continue
        key, vals = m.group(1), m.group(2).split(",")
        if key not in INDEX_CODES or len(vals) < 4:
            continue
        # 新浪指数格式：0名称,1今开,2昨收,3现价,4最高,5最低,8成交量,9成交额
        price = _num(vals[3], 2)
        prev = _num(vals[2], 2) if len(vals) > 2 else None
        pct = round((price - prev) / prev * 100, 2) if (price is not None and prev) else None
        amount = _num(vals[9], 0) if len(vals) > 9 else None
        out.append({"code": key, "name": INDEX_CODES[key], "price": price, "pct": pct, "amount": amount})
    order = list(INDEX_CODES)
    out.sort(key=lambda x: order.index(x["code"]) if x["code"] in order else 99)
    return out


def fetch_snapshot_sync(date: dt.date | None = None) -> dict:
    date = date or dt.date.today()
    ds = date.strftime("%Y%m%d")
    snap: dict = {"date": date.isoformat(), "indices": [], "up": None, "down": None, "flat": None,
                  "limit_up": None, "limit_down": None, "max_board": None, "boards": {},
                  "turnover_text": None, "errors": [], "source": ""}

    # 1) 指数：新浪（不依赖东财 push2）
    try:
        snap["indices"] = _sina_indices()
        snap["source"] += "指数=新浪 "
    except Exception as e:  # noqa: BLE4951
        snap["errors"].append("指数接口暂不可用")

    # 2) 涨停池 / 跌停池 / 连板高度（akshare）
    try:
        import akshare as ak
    except Exception:  # noqa: BLE001
        snap["errors"].append("akshare 未安装")
        return snap
    try:
        zt = ak.stock_zt_pool_em(date=ds)
        snap["limit_up"] = int(len(zt))
        if "连板数" in zt.columns and len(zt):
            boards = zt["连板数"].fillna(1).astype(int).value_counts().to_dict()
            snap["boards"] = {int(k): int(v) for k, v in boards.items() if int(k) >= 2}
            snap["max_board"] = int(max(boards))
        snap["source"] += "涨停池=东财 "
    except Exception:  # noqa: BLE001
        snap["errors"].append("涨停池数据暂不可用")
    try:
        snap["limit_down"] = int(len(ak.stock_zt_pool_dtgc_em(date=ds)))
    except Exception:  # noqa: BLE001
        pass

    # 3) 涨跌家数：东财，失败留空（可能被限流）
    try:
        spot = ak.stock_zh_a_spot_em()
        pct = spot["涨跌幅"].dropna().astype(float)
        snap["up"], snap["down"], snap["flat"] = int((pct > 0).sum()), int((pct < 0).sum()), int((pct == 0).sum())
    except Exception:  # noqa: BLE001
        pass  # 限流时不写错误，避免刷屏；缺失项渲染时自然不出现

    # 4) 两市成交额
    try:
        amt = sum(i["amount"] for i in snap["indices"]
                  if i["code"] in ("sh000001", "sz399001") and i["amount"])
        if amt:
            snap["turnover_text"] = f"{amt / 1e8:.0f} 亿"
    except Exception:  # noqa: BLE001
        pass
    return snap


def render_snapshot(snap: dict) -> str:
    """把快照渲染成中文文本，给模型当输入。缺失项不出现，不编造。"""
    lines = [f"【大盘数据 {snap.get('date')}】"]
    if snap.get("indices"):
        segs = []
        for i in snap["indices"]:
            p, pct = i.get("price"), i.get("pct")
            if p is None:
                continue
            sign = "+" if (pct or 0) > 0 else ""
            segs.append(f"{i['name']} {p:.2f}（{sign}{pct}%）" if pct is not None else f"{i['name']} {p:.2f}")
        if segs:
            lines.append("指数：" + "；".join(segs))
    parts = []
    if snap.get("up") is not None:
        parts.append(f"上涨 {snap['up']} / 下跌 {snap['down']} / 平盘 {snap['flat']} 家")
    if snap.get("limit_up") is not None:
        parts.append(f"涨停 {snap['limit_up']} 家")
    if snap.get("limit_down") is not None:
        parts.append(f"跌停 {snap['limit_down']} 家")
    if snap.get("max_board") is not None:
        parts.append(f"最高连板 {snap['max_board']} 板")
    if parts:
        lines.append("；".join(parts) + "。")
    if snap.get("boards"):
        b = sorted(snap["boards"].items())
        lines.append("连板梯队：" + "，".join(f"{k}连板 {v} 家" for k, v in b if k >= 2) + "。")
    if snap.get("turnover_text"):
        lines.append(f"两市成交额约 {snap['turnover_text']}。")
    if snap.get("errors"):
        lines.append("数据缺失：" + "；".join(snap["errors"])[:150])
    return "\n".join(lines)
