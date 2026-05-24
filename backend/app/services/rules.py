"""
固定输入 + 规则：板块热度分、异动强度、概念聚合统计。
"""
from __future__ import annotations

from collections import Counter

from app.models.schemas import (
    AnomalyReport,
    ConceptItem,
    FixedInputRow,
    LimitUpItem,
    SectorItem,
)


def sector_heat_score(change_pct: float, rank_index: int, total: int) -> float:
    """涨跌幅与排名综合热度（0~100）。"""
    rank_part = (1.0 - rank_index / max(total, 1)) * 40.0
    ch = max(min(change_pct, 10.0), -10.0)
    ch_part = (ch + 10) / 20.0 * 60.0
    return round(max(0.0, min(100.0, rank_part + ch_part)), 2)


def build_sector_items(raw: list[dict]) -> list[SectorItem]:
    n = len(raw)
    items: list[SectorItem] = []
    for i, row in enumerate(raw):
        sc = sector_heat_score(row.get("change_pct", 0.0), i, max(n, 1))
        items.append(
            SectorItem(
                code=row.get("code", ""),
                name=row.get("name", ""),
                change_pct=row.get("change_pct", 0.0),
                turnover=row.get("turnover"),
                amount=row.get("amount"),
                heat_score=sc,
            )
        )
    return items


def build_concept_items(raw: list[dict]) -> list[ConceptItem]:
    n = len(raw)
    items: list[ConceptItem] = []
    for i, row in enumerate(raw):
        sc = sector_heat_score(row.get("change_pct", 0.0), i, max(n, 1))
        items.append(
            ConceptItem(
                code=row.get("code", ""),
                name=row.get("name", ""),
                change_pct=row.get("change_pct", 0.0),
                heat_score=sc,
            )
        )
    return items


def aggregate_fixed_input(rows: list[FixedInputRow]) -> dict:
    """对上传/固定的股票列表做板块聚合与简单统计。"""
    by_sector: Counter[str] = Counter()
    changes: list[float] = []
    for r in rows:
        sec = r.sector.strip() or "未分类"
        by_sector[sec] += 1
        changes.append(r.change_pct)
    avg = sum(changes) / len(changes) if changes else 0.0
    top_sectors = [s for s, _ in by_sector.most_common(10)]
    return {
        "count": len(rows),
        "avg_change_pct": round(avg, 4),
        "sector_distribution": dict(by_sector.most_common(20)),
        "top_sectors": top_sectors,
    }


def build_anomaly_report(zt_raw: list[dict], top_n: int = 30) -> AnomalyReport:
    items: list[LimitUpItem] = []
    changes: list[float] = []
    for row in zt_raw[:200]:
        c = row.get("change_pct", 0.0)
        changes.append(c)
        items.append(
            LimitUpItem(
                code=str(row.get("code", "")),
                name=str(row.get("name", "")),
                change_pct=float(c),
                first_limit_time=row.get("first_limit_time"),
                reason=row.get("reason"),
            )
        )
    avg = sum(changes) / len(changes) if changes else None
    # 简化：用涨停家数作为异动强度标签来源
    top_sectors: list[str] = []
    return AnomalyReport(
        limit_up_count=len(zt_raw),
        avg_change_pct=round(avg, 4) if avg is not None else None,
        top_sectors=top_sectors,
        items=items[:top_n],
    )
