"""
市场要闻 / 快讯：统一通过 AkShare 获取（财新数据通 + 东财个股新闻聚合），不再做 HTML 抓取。
"""
from __future__ import annotations

import asyncio
from typing import Any

import akshare as ak
import pandas as pd


def _dedup_add(
    bucket: list[dict[str, str]],
    seen: set[str],
    title: str,
    url: str,
    time_s: str,
    source: str,
    limit: int,
) -> bool:
    """返回 True 表示已达条数上限。"""
    t = (title or "").strip()
    if len(t) < 4 or t in seen:
        return len(bucket) >= limit
    seen.add(t)
    u = (url or "").strip() or "#"
    if u.startswith("//"):
        u = "https:" + u
    bucket.append({"title": t, "url": u, "time": time_s or "", "source": source})
    return len(bucket) >= limit


def _fetch_news_sync(limit: int) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    seen: set[str] = set()

    # 1. 财新数据通（宏观/市场类快讯）
    try:
        df = ak.stock_news_main_cx()
        if df is not None and not df.empty:
            for _, row in df.iterrows():
                summ = row.get("summary")
                title = str(summ).strip() if summ is not None and not pd.isna(summ) else ""
                url = str(row.get("url", "")).strip() if pd.notna(row.get("url")) else ""
                tag = str(row.get("tag", "")).strip() if pd.notna(row.get("tag")) else ""
                if tag:
                    title = f"[{tag}] {title}" if title else tag
                if _dedup_add(items, seen, title, url, "", "akshare-caixin", limit):
                    return items[:limit]
    except Exception:
        pass

    # 2. 东方财富-个股新闻（用大票/指数成分代码聚合市场相关要闻）
    for symbol in ("000001", "399001", "600519"):
        try:
            df = ak.stock_news_em(symbol=symbol)
        except Exception:
            continue
        if df is None or df.empty:
            continue
        for _, row in df.iterrows():
            title = str(row.get("新闻标题", "")).strip()
            url = str(row.get("新闻链接", "")).strip()
            tm = row.get("发布时间")
            time_s = "" if tm is None or pd.isna(tm) else str(tm)
            if _dedup_add(items, seen, title, url, time_s, "akshare-eastmoney-news", limit):
                return items[:limit]

    return items[:limit]


async def fetch_news_akshare(limit: int = 30) -> list[dict[str, Any]]:
    """异步包装，避免阻塞事件循环。"""
    return await asyncio.to_thread(_fetch_news_sync, limit)


# 兼容旧名
async def crawl_eastmoney_cjxw_news(limit: int = 30) -> list[dict[str, Any]]:
    return await fetch_news_akshare(limit)
