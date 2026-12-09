import math
from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import AgentLog
from app.schemas.monitoring import (
    AgentStat, IntentStat, LogListOut, LogOut, MonitoringSummary, TimePoint,
)

FAILURE = ("error", "timeout")


def _num(value, digits: int = 1) -> float:
    return round(float(value or 0), digits)


def get_summary(db: Session, hours: int) -> MonitoringSummary:
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    in_range = AgentLog.created_at >= since
    failed = AgentLog.status.in_(FAILURE)

    # One row per chat message: its total time and whether any step failed
    per_request = (
        db.query(
            AgentLog.request_id.label("rid"),
            func.max(AgentLog.total_ms).label("ms"),
            func.bool_or(failed).label("failed"),
        )
        .filter(in_range)
        .group_by(AgentLog.request_id)
        .subquery()
    )
    requests, avg_ms, p95_ms, failed_requests = (
        db.query(
            func.count(),
            func.coalesce(func.avg(per_request.c.ms), 0),
            func.coalesce(func.percentile_cont(0.95).within_group(per_request.c.ms), 0),
            func.count().filter(per_request.c.failed),
        )
        .select_from(per_request)
        .one()
    )

    steps = db.query(func.count(AgentLog.id)).filter(in_range).scalar() or 0
    timeouts = db.query(func.count(AgentLog.id)).filter(in_range, AgentLog.status == "timeout").scalar() or 0
    unknown = db.query(func.count(AgentLog.id)).filter(in_range, AgentLog.intent == "unknown").scalar() or 0
    by_status = dict(
        db.query(AgentLog.status, func.count(AgentLog.id)).filter(in_range).group_by(AgentLog.status).all()
    )

    count = func.count(AgentLog.id)
    agent_rows = (
        db.query(
            AgentLog.agent, count, count.filter(failed),
            func.coalesce(func.avg(AgentLog.latency_ms), 0),
            func.coalesce(func.percentile_cont(0.95).within_group(AgentLog.latency_ms), 0),
        )
        .filter(in_range).group_by(AgentLog.agent).order_by(count.desc()).all()
    )
    intent_rows = (
        db.query(AgentLog.intent, count)
        .filter(in_range).group_by(AgentLog.intent).order_by(count.desc()).limit(15).all()
    )

    unit = "hour" if hours <= 72 else "day"
    bucket = func.date_trunc(unit, AgentLog.created_at).label("bucket")
    distinct_requests = func.count(func.distinct(AgentLog.request_id))
    timeline_rows = (
        db.query(bucket, distinct_requests, distinct_requests.filter(failed))
        .filter(in_range).group_by(bucket).order_by(bucket).all()
    )

    return MonitoringSummary(
        hours=hours,
        bucket=unit,
        requests=int(requests),
        failed_requests=int(failed_requests),
        failure_rate=_num(failed_requests / requests * 100) if requests else 0.0,
        avg_response_ms=_num(avg_ms),
        p95_response_ms=_num(p95_ms),
        steps=int(steps),
        timeouts=int(timeouts),
        unknown_intents=int(unknown),
        by_status=by_status,
        by_agent=[AgentStat(agent=a, steps=int(n), failures=int(f), avg_ms=_num(avg), p95_ms=_num(p95))
                  for a, n, f, avg, p95 in agent_rows],
        by_intent=[IntentStat(intent=i, count=int(n)) for i, n in intent_rows],
        timeline=[TimePoint(bucket=b, requests=int(r), failures=int(f)) for b, r, f in timeline_rows],
    )


def list_logs(
    db: Session, hours: int, status: str | None, agent: str | None, page: int, page_size: int
) -> LogListOut:
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    query = db.query(AgentLog).filter(AgentLog.created_at >= since)
    if status == "failures":
        query = query.filter(AgentLog.status.in_(FAILURE))
    elif status:
        query = query.filter(AgentLog.status == status)
    if agent:
        query = query.filter(AgentLog.agent == agent)

    total = query.count()
    rows = (
        query.order_by(AgentLog.created_at.desc(), AgentLog.id.desc())
        .offset((page - 1) * page_size).limit(page_size).all()
    )
    return LogListOut(
        items=[LogOut.model_validate(r) for r in rows],
        total=total, page=page, page_size=page_size,
        total_pages=math.ceil(total / page_size) if total else 0,
    )