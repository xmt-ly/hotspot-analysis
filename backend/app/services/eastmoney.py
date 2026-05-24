"""
行情数据：通过 AkShare 获取（底层仍多为东财等源，由 AkShare 统一维护接口）。
异步路由中通过 asyncio.to_thread 调用，避免阻塞事件循环。
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from typing import Any

import akshare as ak
import pandas as pd

def _safe_float(x: Any, default: float = 0.0) -> float:
    try:
        if x is None or (isinstance(x, float) and pd.isna(x)):
            return default
        if x == "-":
            return default
        return float(x)
    except (TypeError, ValueError):
        return default


def _fetch_sector_boards_sync(page: int, page_size: int) -> list[dict[str, Any]]:
    df = ak.stock_board_industry_name_em()
    if df is None or df.empty:
        return []
    df = df.sort_values("涨跌幅", ascending=False).reset_index(drop=True)
    start = (page - 1) * page_size
    df = df.iloc[start : start + page_size]
    out: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        amt = row.get("总市值")
        amount_yi = None
        if amt is not None and not pd.isna(amt):
            try:
                amount_yi = float(amt) / 1e8
            except (TypeError, ValueError):
                amount_yi = None
        out.append(
            {
                "code": str(row.get("板块代码", "")),
                "name": str(row.get("板块名称", "")),
                "change_pct": _safe_float(row.get("涨跌幅")),
                "turnover": _safe_float(row.get("换手率")) if pd.notna(row.get("换手率")) else None,
                "amount": amount_yi,
            }
        )
    return out


def _fetch_concept_boards_sync(page: int, page_size: int) -> list[dict[str, Any]]:
    df = ak.stock_board_concept_name_em()
    if df is None or df.empty:
        return []
    df = df.sort_values("涨跌幅", ascending=False).reset_index(drop=True)
    start = (page - 1) * page_size
    df = df.iloc[start : start + page_size]
    out: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        out.append(
            {
                "code": str(row.get("板块代码", "")),
                "name": str(row.get("板块名称", "")),
                "change_pct": _safe_float(row.get("涨跌幅")),
            }
        )
    return out


def _candidate_trade_dates() -> list[str]:
    """向前尝试若干自然日，用于非交易日或空数据时换日期。"""
    out: list[str] = []
    d = datetime.now().date()
    for i in range(12):
        out.append((d - timedelta(days=i)).strftime("%Y%m%d"))
    return out


def _fetch_zt_pool_sync(page_index: int, page_size: int) -> list[dict[str, Any]]:
    """涨停池：优先使用最近有数据的交易日。"""
    df = pd.DataFrame()
    for ds in _candidate_trade_dates():
        try:
            df = ak.stock_zt_pool_em(date=ds)
        except Exception:
            continue
        if df is not None and not df.empty:
            break
    if df is None or df.empty:
        return []
    start = page_index * page_size
    df = df.iloc[start : start + page_size]
    out: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        ft = row.get("首次封板时间")
        if ft is None or (isinstance(ft, float) and pd.isna(ft)):
            ft_s = None
        else:
            s = "".join(c for c in str(ft).strip() if c.isdigit())
            ft_s = s.zfill(6)[-6:] if s else None
        out.append(
            {
                "code": str(row.get("代码", "")),
                "name": str(row.get("名称", "")),
                "change_pct": _safe_float(row.get("涨跌幅")),
                "first_limit_time": ft_s,
                "reason": None,
            }
        )
    return out


async def fetch_sector_boards(page: int = 1, page_size: int = 50) -> list[dict[str, Any]]:
    """沪深行业板块排行（AkShare）。"""
    return await asyncio.to_thread(_fetch_sector_boards_sync, page, page_size)


async def fetch_concept_boards(page: int = 1, page_size: int = 50) -> list[dict[str, Any]]:
    """概念板块（AkShare）。"""
    return await asyncio.to_thread(_fetch_concept_boards_sync, page, page_size)


async def fetch_zt_pool(page_index: int = 0, page_size: int = 100) -> list[dict[str, Any]]:
    """涨停股池（AkShare）。"""
    return await asyncio.to_thread(_fetch_zt_pool_sync, page_index, page_size)
