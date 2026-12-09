from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AgentStat(BaseModel):
    agent: str
    steps: int
    failures: int
    avg_ms: float
    p95_ms: float


class IntentStat(BaseModel):
    intent: str
    count: int


class TimePoint(BaseModel):
    bucket: datetime
    requests: int
    failures: int


class MonitoringSummary(BaseModel):
    hours: int
    bucket: str                     # hour | day
    requests: int                   # chat messages
    failed_requests: int            # messages where any step had an error or timeout
    failure_rate: float             # percent
    avg_response_ms: float
    p95_response_ms: float
    steps: int
    timeouts: int
    unknown_intents: int
    by_status: dict[str, int]
    by_agent: list[AgentStat]
    by_intent: list[IntentStat]
    timeline: list[TimePoint]


class LogOut(BaseModel):
    id: int
    request_id: str
    created_at: datetime
    user_id: int | None
    agent: str
    intent: str
    status: str
    latency_ms: int
    total_ms: int
    error: str | None
    meta: dict

    model_config = ConfigDict(from_attributes=True)


class LogListOut(BaseModel):
    items: list[LogOut]
    total: int
    page: int
    page_size: int
    total_pages: int