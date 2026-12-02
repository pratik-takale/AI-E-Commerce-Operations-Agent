from sqlalchemy import case
from sqlalchemy.orm import Session

from app.models import SupportTicket
from app.utils.ticket_workflow import ACTIVE_STATUSES


def get_by_id(db: Session, ticket_id: int) -> SupportTicket | None:
    return db.get(SupportTicket, ticket_id)


def get_for_update(db: Session, ticket_id: int) -> SupportTicket | None:
    """Lock the row so two admins cannot update the same ticket at the same time."""
    return db.query(SupportTicket).filter(SupportTicket.id == ticket_id).with_for_update().first()


def create(
    db: Session, user_id: int, order_id: int | None, ticket_type: str, issue: str, priority: str
) -> SupportTicket:
    ticket = SupportTicket(
        user_id=user_id,
        order_id=order_id,
        ticket_type=ticket_type,
        issue=issue,
        status="open",
        priority=priority,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


def find_active_duplicate(
    db: Session, user_id: int, order_id: int, ticket_type: str
) -> SupportTicket | None:
    return (
        db.query(SupportTicket)
        .filter(
            SupportTicket.user_id == user_id,
            SupportTicket.order_id == order_id,
            SupportTicket.ticket_type == ticket_type,
            SupportTicket.status.in_(ACTIVE_STATUSES),
        )
        .first()
    )


def list_by_user(
    db: Session, user_id: int, status: str | None, page: int, page_size: int
) -> tuple[list[SupportTicket], int]:
    query = db.query(SupportTicket).filter(SupportTicket.user_id == user_id)
    if status:
        query = query.filter(SupportTicket.status == status)
    total = query.count()
    items = (
        query.order_by(SupportTicket.created_at.desc(), SupportTicket.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


def list_all(
    db: Session,
    status: str | None,
    priority: str | None,
    ticket_type: str | None,
    page: int,
    page_size: int,
) -> tuple[list[SupportTicket], int]:
    query = db.query(SupportTicket)
    if status:
        query = query.filter(SupportTicket.status == status)
    if priority:
        query = query.filter(SupportTicket.priority == priority)
    if ticket_type:
        query = query.filter(SupportTicket.ticket_type == ticket_type)

    total = query.count()

    # Work queue order: high priority first, then oldest first
    priority_rank = case(
        (SupportTicket.priority == "high", 0),
        (SupportTicket.priority == "medium", 1),
        else_=2,
    )
    items = (
        query.order_by(priority_rank, SupportTicket.created_at.asc(), SupportTicket.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total