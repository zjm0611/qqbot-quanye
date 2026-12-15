"""行情快照：用 akshare（东方财富接口）抓当日收盘数据。

每项都独立 try/except，缺哪项写哪项，不编造。akshare 为同步库，调用方用 asyncio.to_thread 包住。
"""
from __future__ import annotations

import datetime as dt

INDEX_CODES = {
    "000001": "上证指数",
    "399001": "深证成指",
    "399006": "创业板指",
    "000688": "科创50",
    "899050": "北证50",
}


def _num(x, nd: int = 0):
    try:
        return round(float(x), nd)
    except Exception:  # noqa: BLE001
        return None


def fetch_snapshot_sync(date: dt.date | None = None) -> dict:
    """返回结构化快照 dict。任何一项失败都记录到 errors 并置 None。"""
    date = date or dt.date.today()
    ds = date.strftime("%Y%m%d")
    snap: dict = {"date": date.isoformat(), "indices": [], "up": None, "down": None, "flat": None,
                  "limit_up": None, "limit_down": None, "max_board": None, "boards": {},
                  "turnover_text": None, "errors": []}
    try:
        import akshare as ak
    except Exception as e:  # noqa: BLE001
        snap["errors"].append(f"akshare 未安装: {e}")
        return snap

    # 1) 指数
    try:
        df = ak.stock_zh_index_spot_em(symbol="沪深重要指数")
        col_code = "代码" if "代码" in df.columns else df.columns[1]
        for _, row in df.iterrows():
            code = str(row.get(col_code, "")).zfill(6)
            if code in INDEX_CODES:
                snap["indices"].append({
                    "code": code, "name": INDEX_CODES[code],
                    "price": _num(row.get("最新价"), 2),
                    "pct": _num(row.get("涨跌幅"), 2),
                    "amount": _num(row.get("成交额"), 0),
                })
        order = list(INDEX_CODES)
        snap["indices"].sort(key=lambda x: order.index(x["code"]) if x["code"] in order else 99)
    except Exception as e:  # noqa: BLE001
        snap["errors"].append(f"指数: {e}")

    # 2) 涨停池 / 跌停池
    try:
        zt = ak.stock_zt_pool_em(date=ds)
        snap["limit_up"] = int(len(zt))
        if "连板数" in zt.columns and len(zt):
            boards = zt["连板数"].fillna(1).astype(int).value_counts().to_dict()
            snap["boards"] = {int(k): int(v) for k, v in boards.items() if int(k) >= 2}
            snap["max_board"] = int(max(boards))
    except Exception as e:  # noqa: BLE001
        snap["errors"].append(f"涨停池: {e}")
    try:
        dt_pool = ak.stock_zt_pool_dtgc_em(date=ds)
        snap["limit_down"] = int(len(dt_pool))
    except Exception as e:  # noqa: BLE001
        snap["errors"].append(f"跌停池: {e}")

    # 3) 涨跌家数
    try:
        spot = ak.stock_zh_a_spot_em()
        pct = spot["涨跌幅"].dropna().astype(float)
        snap["up"] = int((pct > 0).sum())
        snap["down"] = int((pct < 0).sum())
        snap["flat"] = int((pct == 0).sum())
    except Exception as e:  # noqa: BLE001
        snap["errors"].append(f"涨跌家数: {e}")

    # 4) 两市成交额（沪深指数成交额相加，单位换算为亿）
    try:
        amt = sum(i["amount"] for i in snap["indices"] if i["code"] in ("000001", "399001") and i["amount"])
        if amt:
            snap["turnover_text"] = f"{amt / 1e8:.0f} 亿" if amt > 1e8 else f"{amt / 1e4:.0f} 亿"
            if amt > 1e12:  # 已经是元的量级
                snap["turnover_text"] = f"{amt / 1e8:.0f} 亿"
    except Exception:  # noqa: BLE001
        pass
    return snap


def render_snapshot(snap: dict) -> str:
    """把快照渲染成一段中文文本（给模型当输入，也给日志看）。"""
    lines = [f"【收盘数据 {snap.get('date')}】"]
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
        parts.append(f"上涨 {snap['up']} 家 / 下跌 {snap['down']} 家 / 平盘 {snap['flat']} 家")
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
        lines.append("数据缺失（这些项不要编造）：" + "；".join(snap["errors"])[:300])
    return "\n".join(lines)
