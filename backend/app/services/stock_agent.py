"""
股票热点分析 Agent：LangChain create_agent（工具循环）。
优先使用通义千问（DashScope 兼容 OpenAI 接口）；未配置任何 LLM 密钥时使用规则 + 工具结果拼接。
"""
from __future__ import annotations

import re

from langchain.agents import create_agent
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI

from app.config import get_settings
from app.services.eastmoney_sync import sync_fetch_sectors, sync_fetch_zt_brief


@tool
def sector_rotation_brief() -> str:
    """获取当前沪深板块涨幅前列摘要，用于判断板块轮动与热点方向。"""
    try:
        rows = sync_fetch_sectors(15)
    except Exception as e:
        return f"板块数据暂不可用: {e}"
    lines = [f"{r['name']}: {r['change_pct']:.2f}%" for r in rows[:10]]
    return "涨幅靠前板块:\n" + "\n".join(lines)


@tool
def limit_up_brief() -> str:
    """获取涨停池数量与部分涨停股名称，用于异动与情绪侧写。"""
    try:
        n, names = sync_fetch_zt_brief(40)
    except Exception as e:
        return f"涨停数据暂不可用: {e}"
    if n == 0:
        return "当前未获取到涨停池数据（可能为非交易时段或接口变更）。"
    sample = "、".join(names[:12])
    return f"涨停家数约 {n}；示例: {sample}"


def _fallback_agent(message: str) -> tuple[str, list[str]]:
    """无 LLM 时的简单意图路由。"""
    trace: list[str] = []
    parts: list[str] = []
    msg = message.strip()
    if re.search(r"涨停|异动|封板", msg):
        trace.append("limit_up_brief")
        parts.append(limit_up_brief.invoke({}))
    if re.search(r"板块|概念|轮动|热点", msg):
        trace.append("sector_rotation_brief")
        parts.append(sector_rotation_brief.invoke({}))
    if not parts:
        trace.append("sector_rotation_brief")
        trace.append("limit_up_brief")
        parts.append(sector_rotation_brief.invoke({}))
        parts.append(limit_up_brief.invoke({}))
    header = "【离线模式：未配置 QWEN_API_KEY / DASHSCOPE_API_KEY 或 OPENAI_API_KEY，以下为工具结果汇总】\n"
    return header + "\n\n".join(parts), trace


def _last_ai_text(result: dict) -> str:
    msgs = result.get("messages") or []
    for m in reversed(msgs):
        t = getattr(m, "type", None) or m.__class__.__name__
        if t in ("ai", "AIMessage"):
            c = getattr(m, "content", "")
            if c:
                return str(c)
    return str(result)


def _make_chat_llm(settings):
    """通义千问优先，其次 OpenAI（均走 OpenAI 兼容 Chat 协议）。"""
    qk = settings.qwen_api_key or settings.dashscope_api_key
    if qk:
        return ChatOpenAI(
            model=settings.qwen_model,
            api_key=qk,
            base_url=settings.qwen_base_url,
            temperature=0.2,
        )
    if settings.openai_api_key:
        return ChatOpenAI(
            model=settings.openai_model,
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url or None,
            temperature=0.2,
        )
    return None


def run_stock_agent(user_message: str) -> tuple[str, list[str]]:
    settings = get_settings()
    tools = [sector_rotation_brief, limit_up_brief]

    llm = _make_chat_llm(settings)
    if llm is None:
        return _fallback_agent(user_message)
    agent = create_agent(
        llm,
        tools,
        system_prompt=(
            "你是 A 股热点分析助手，擅长结合板块轮动与涨停异动解读盘面。"
            "先用工具拉取数据，再给出简洁、可执行的观点，避免编造具体价位。"
        ),
    )
    result = agent.invoke({"messages": [HumanMessage(content=user_message)]})
    out = _last_ai_text(result if isinstance(result, dict) else {"messages": []})
    use_qwen = bool(settings.qwen_api_key or settings.dashscope_api_key)
    trace: list[str] = [
        "create_agent",
        f"llm={'qwen' if use_qwen else 'openai'}",
        settings.qwen_model if use_qwen else settings.openai_model,
    ]
    return out, trace
