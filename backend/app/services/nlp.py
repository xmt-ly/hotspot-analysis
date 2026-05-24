"""
中文分词 + 简单情感词典 + 关键词权重（规则 + 统计）。
"""
from __future__ import annotations

import math
import re
from collections import Counter

import jieba
import jieba.analyse

_POS = {
    "涨",
    "利好",
    "突破",
    "增长",
    "盈利",
    "复苏",
    "签约",
    "中标",
    "扩产",
    "增持",
    "回购",
    "超预期",
}
_NEG = {
    "跌",
    "利空",
    "下滑",
    "亏损",
    "风险",
    "调查",
    "减持",
    "质押",
    "退市",
    "警示",
    "处罚",
}

_STOP = {
    "的",
    "了",
    "和",
    "是",
    "在",
    "与",
    "及",
    "等",
    "将",
    "为",
    "对",
    "被",
    "有",
    "中",
    "月",
    "日",
    "年",
    "公司",
    "股份",
    "股票",
    "市场",
    "消息",
    "表示",
    "进行",
}


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def extract_keywords_tfidf(texts: list[str], top_k: int = 20) -> list[tuple[str, float]]:
    corpus = [_clean(t) for t in texts if t and t.strip()]
    if not corpus:
        return []
    # 合并语料用 TF-IDF 抽词
    doc = "\n".join(corpus)
    tags = jieba.analyse.extract_tags(doc, topK=top_k, withWeight=True)
    out: list[tuple[str, float]] = []
    for w, wt in tags:
        if w in _STOP or len(w) < 2:
            continue
        out.append((w, float(wt)))
    return out[:top_k]


def sentiment_scores(texts: list[str]) -> tuple[float, float, float]:
    """返回 (positive, negative, neutral) 比例，基于词典命中次数。"""
    pos_hits = 0
    neg_hits = 0
    for t in texts:
        s = _clean(t)
        for w in _POS:
            if w in s:
                pos_hits += 1
        for w in _NEG:
            if w in s:
                neg_hits += 1
    total = pos_hits + neg_hits + 1
    pr = pos_hits / total
    nr = neg_hits / total
    neut = max(0.0, 1.0 - pr - nr)
    # 归一化
    ssum = pr + nr + neut
    if ssum <= 0:
        return 0.33, 0.33, 0.34
    return pr / ssum, nr / ssum, neut / ssum


def topic_weights_from_counter(counter: Counter, top_k: int = 15) -> list[tuple[str, float]]:
    items = counter.most_common(top_k * 2)
    if not items:
        return []
    max_c = max(c for _, c in items)
    out: list[tuple[str, float]] = []
    for w, c in items:
        if w in _STOP or len(w) < 2:
            continue
        out.append((w, math.sqrt(c / max(max_c, 1))))
        if len(out) >= top_k:
            break
    return out
