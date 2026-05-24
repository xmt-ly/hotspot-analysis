from __future__ import annotations

import csv
import io
from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.models.schemas import (
    AgentChatRequest,
    AgentChatResponse,
    ConceptItem,
    FixedInputRow,
    NewsItem,
    SectorItem,
    SentimentSummary,
    TopicKeyword,
)
from app.services import crawler, eastmoney, nlp, rules
from app.services.stock_agent import run_stock_agent

router = APIRouter()


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/sector/boards", response_model=list[SectorItem])
async def sector_boards() -> list[SectorItem]:
    try:
        raw = await eastmoney.fetch_sector_boards(1, 50)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"AkShare 行业板块数据失败: {e}") from e
    return rules.build_sector_items(raw)


@router.get("/sector/concepts", response_model=list[ConceptItem])
async def sector_concepts() -> list[ConceptItem]:
    try:
        raw = await eastmoney.fetch_concept_boards(1, 50)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"AkShare 概念板块数据失败: {e}") from e
    return rules.build_concept_items(raw)


@router.get("/anomaly/limit-up")
async def anomaly_limit_up() -> dict[str, Any]:
    try:
        raw = await eastmoney.fetch_zt_pool(0, 100)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"AkShare 涨停池数据失败: {e}") from e
    rep = rules.build_anomaly_report(raw, top_n=40)
    return rep.model_dump()


@router.get("/sentiment/news")
async def sentiment_news() -> dict[str, Any]:
    try:
        news = await crawler.fetch_news_akshare(40)
    except Exception:
        news = []
    texts = [n["title"] for n in news]
    kw = nlp.extract_keywords_tfidf(texts, top_k=25)
    pr, nr, neut = nlp.sentiment_scores(texts)
    summary = SentimentSummary(
        positive_ratio=round(pr, 4),
        negative_ratio=round(nr, 4),
        neutral_ratio=round(neut, 4),
        topics=[TopicKeyword(word=w, weight=round(wt, 4)) for w, wt in kw],
    )
    return {
        "summary": summary.model_dump(),
        "news": [NewsItem(**{**n, "time": n.get("time"), "source": n.get("source")}) for n in news[:30]],
    }


@router.post("/input/fixed/csv")
async def upload_fixed_csv(file: UploadFile = File(...)) -> dict[str, Any]:
    raw = await file.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("gbk", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    rows: list[FixedInputRow] = []
    for row in reader:
        sym = (row.get("symbol") or row.get("代码") or row.get("code") or "").strip()
        if not sym:
            continue
        name = (row.get("name") or row.get("名称") or "").strip()
        sector = (row.get("sector") or row.get("板块") or "").strip()
        try:
            ch = float(row.get("change_pct") or row.get("涨跌幅") or 0)
        except (TypeError, ValueError):
            ch = 0.0
        vol = row.get("volume") or row.get("成交量")
        try:
            v = float(vol) if vol not in (None, "") else None
        except (TypeError, ValueError):
            v = None
        rows.append(FixedInputRow(symbol=sym, name=name, sector=sector, change_pct=ch, volume=v))
    if not rows:
        raise HTTPException(status_code=400, detail="CSV 无有效行，需包含 symbol/代码 列")
    agg = rules.aggregate_fixed_input(rows)
    return {"rows": [r.model_dump() for r in rows[:500]], "aggregate": agg}


@router.post("/agent/chat", response_model=AgentChatResponse)
async def agent_chat(body: AgentChatRequest) -> AgentChatResponse:
    if not body.message.strip():
        raise HTTPException(status_code=400, detail="message 不能为空")
    reply, trace = run_stock_agent(body.message)
    return AgentChatResponse(reply=reply, tool_trace=trace)


@router.get("/sample/fixed")
async def sample_fixed() -> dict[str, Any]:
    """内置示例固定输入，便于前端演示规则统计。"""
    rows = [
        FixedInputRow(symbol="000001", name="平安银行", sector="银行", change_pct=1.2),
        FixedInputRow(symbol="600519", name="贵州茅台", sector="白酒", change_pct=-0.5),
        FixedInputRow(symbol="300750", name="宁德时代", sector="电池", change_pct=2.1),
    ]
    return {"rows": [r.model_dump() for r in rows], "aggregate": rules.aggregate_fixed_input(rows)}
