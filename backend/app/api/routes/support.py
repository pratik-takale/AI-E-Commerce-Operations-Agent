from fastapi import APIRouter, Depends, Query, Response,HTTPException
from sqlalchemy.orm import Session

from app.agents import support_agent
from app.api.deps import get_current_user, rate_limit_user, require_admin
from app.config import settings
from app.database import get_db
from app.models import User, Order, SupportTicket
from app.schemas.support import (
    AdminTicketUpdate, SupportMessage, SupportReply, TicketCreate,
    TicketCreated, TicketListOut, TicketOut,
)
from app.services import support_service
from app.utils.ticket_workflow import TicketPriority, TicketStatus, TicketType
from app.schemas.refund import ReturnCompleteRequest
from app.services import return_service
router = APIRouter()

support_rate_limit = rate_limit_user("support", settings.CHAT_RATE_LIMIT_PER_MINUTE)


@router.post("/message", response_model=SupportReply, summary="Talk to the Support Agent")
def support_message(
    body: SupportMessage,
    db: Session = Depends(get_db),
    user: User = Depends(support_rate_limit),
):
    return support_agent.handle_message(db, user, body.message, body.order_id)


@router.post(
    "/tickets",
    response_model=TicketCreated,
    status_code=201,
    summary="Create a complaint or return ticket",
)
def create_ticket(
    body: TicketCreate,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ticket, created = support_service.create_ticket(db, user, body.ticket_type, body.issue, body.order_id)
    if not created:
        response.status_code = 200  # an active ticket already existed
    return TicketCreated(
        ticket_id=ticket.id,
        ticket_type=ticket.ticket_type,
        priority=ticket.priority,
        status=ticket.status,
        order_id=ticket.order_id,
        duplicate=not created,
        message=support_service.CREATED_MESSAGE if created else support_service.DUPLICATE_MESSAGE,
    )


@router.get("/tickets", response_model=TicketListOut, summary="My tickets")
def my_tickets(
    status: TicketStatus | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return support_service.list_user_tickets(db, user, status, page, page_size)


@router.get("/tickets/{ticket_id}", response_model=TicketOut, summary="Ticket status")
def ticket_status(
    ticket_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return support_service.get_ticket_for_user(db, ticket_id, user)


# ---------- Admin ----------

@router.get(
    "/admin/tickets",
    response_model=TicketListOut,
    summary="All tickets, work queue order (admin)",
    dependencies=[Depends(require_admin)],
)
def admin_tickets(
    status: TicketStatus | None = Query(None),
    priority: TicketPriority | None = Query(None),
    ticket_type: TicketType | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return support_service.admin_list_tickets(
        db,
        status,
        priority.value if priority else None,
        ticket_type.value if ticket_type else None,
        page,
        page_size,
    )


@router.patch(
    "/admin/tickets/{ticket_id}",
    response_model=TicketOut,
    summary="Update status, priority or reply (admin)",
    dependencies=[Depends(require_admin)],
)
def admin_update_ticket(ticket_id: int, body: AdminTicketUpdate, db: Session = Depends(get_db)):
    return support_service.admin_update_ticket(db, ticket_id, body)

@router.post(
    "/admin/tickets/{ticket_id}/complete-return",
    response_model=TicketOut,
    summary="Complete refunded return (admin)",
    dependencies=[Depends(require_admin)],
)
def complete_return(
    ticket_id: int,
    body: ReturnCompleteRequest,
    db: Session = Depends(get_db),
):
    return return_service.complete_return(
        db=db,
        ticket_id=ticket_id,
        product_received=body.product_received,
        restock=body.restock,
    )
@router.get(
    "/my/order/{order_id}/return",
    response_model=TicketOut | None,
    summary="Get latest return request for my order",
)
def get_my_order_return(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = (
        db.query(Order)
        .filter(
            Order.id == order_id,
            Order.user_id == user.id,
        )
        .first()
    )

    if order is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "ORDER_NOT_FOUND",
                "message": "Order not found.",
            },
        )

    ticket = (
        db.query(SupportTicket)
        .filter(
            SupportTicket.order_id == order.id,
            SupportTicket.user_id == user.id,
            SupportTicket.ticket_type == "return",
        )
        .order_by(SupportTicket.id.desc())
        .first()
    )

    return ticket