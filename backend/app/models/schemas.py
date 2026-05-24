from pydantic import BaseModel, Field


class SectorItem(BaseModel):
    code: str
    name: str
    change_pct: float = Field(description="涨跌幅 %")
    turnover: float | None = Field(default=None, description="换手率 %")
    amount: float | None = Field(default=None, description="成交额（亿）")
    heat_score: float = Field(default=0.0, description="规则热度分")


class ConceptItem(BaseModel):
    code: str
    name: str
    change_pct: float
    heat_score: float = 0.0


class NewsItem(BaseModel):
    title: str
    url: str
    time: str | None = None
    source: str | None = None


class TopicKeyword(BaseModel):
    word: str
    weight: float


class SentimentSummary(BaseModel):
    positive_ratio: float = Field(ge=0, le=1)
    negative_ratio: float = Field(ge=0, le=1)
    neutral_ratio: float = Field(ge=0, le=1)
    topics: list[TopicKeyword]


class LimitUpItem(BaseModel):
    code: str
    name: str
    change_pct: float
    first_limit_time: str | None = None
    reason: str | None = None


class AnomalyReport(BaseModel):
    limit_up_count: int
    avg_change_pct: float | None = None
    top_sectors: list[str]
    items: list[LimitUpItem]


class FixedInputRow(BaseModel):
    symbol: str
    name: str = ""
    sector: str = ""
    change_pct: float = 0.0
    volume: float | None = None


class AgentChatRequest(BaseModel):
    message: str
    session_id: str | None = None


class AgentChatResponse(BaseModel):
    reply: str
    tool_trace: list[str] = Field(default_factory=list)
