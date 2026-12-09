import logging
from datetime import datetime, timedelta, timezone

from app.config import settings
from app.database import SessionLocal
from app.models import AgentLog

logger = logging.getLogger(__name__)


def write_rows(rows: list[dict]) -> None:
    """Save log rows in their own database session. Never raises: monitoring must not break chat."""
    if not rows:
        return
    db = SessionLocal()
    try:
        db.add_all([AgentLog(**row) for row in rows])
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Could not write agent logs")
    finally:
        db.close()


def purge_old() -> int:
    """Delete logs older than AGENT_LOG_RETENTION_DAYS. Returns the number of deleted rows."""
    db = SessionLocal()
    try:
        cutoff = datetime.now(timezone.utc) - timedelta(days=settings.AGENT_LOG_RETENTION_DAYS)
        deleted = db.query(AgentLog).filter(AgentLog.created_at < cutoff).delete(synchronize_session=False)
        db.commit()
        return deleted
    except Exception:
        db.rollback()
        logger.exception("Could not purge agent logs")
        return 0
    finally:
        db.close()