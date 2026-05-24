"""供 LangChain 同步工具调用：AkShare 同步接口。"""
from __future__ import annotations

from typing import Any

import akshare as ak
import pandas as pd

from app.services.eastmoney import _candidate_trade_dates, _safe_float


def sync_fetch_sectors(page_size: int = 15) -> list[dict[str, Any]]:
    df = ak.stock_board_industry_name_em()
    if df is None or df.empty:
        return []
    df = df.sort_values("涨跌幅", ascending=False).head(page_size)
    out: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        out.append(
            {
                "name": str(row.get("板块名称", "")),
                "change_pct": _safe_float(row.get("涨跌幅")),
            }
        )
    return out


def sync_fetch_zt_brief(page_size: int = 30) -> tuple[int, list[str]]:
    df = pd.DataFrame()
    for ds in _candidate_trade_dates():
        try:
            df = ak.stock_zt_pool_em(date=ds)
        except Exception:
            continue
        if df is not None and not df.empty:
            break
    if df is None or df.empty:
        return 0, []
    n = len(df)
    names = [str(x) for x in df["名称"].head(page_size).tolist() if pd.notna(x)]
    return n, names[:15]
