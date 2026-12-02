from app.utils.ticket_workflow import TicketStatus, can_transition


def test_normal_flow():
    assert can_transition(TicketStatus.OPEN, TicketStatus.IN_PROGRESS)
    assert can_transition(TicketStatus.IN_PROGRESS, TicketStatus.RESOLVED)
    assert can_transition(TicketStatus.RESOLVED, TicketStatus.CLOSED)


def test_resolved_cannot_be_reopened():
    assert not can_transition(TicketStatus.RESOLVED, TicketStatus.OPEN)
    assert not can_transition(TicketStatus.RESOLVED, TicketStatus.IN_PROGRESS)


def test_cancellation_ticket_can_only_be_rejected_here():
    assert can_transition(TicketStatus.PENDING_APPROVAL, TicketStatus.REJECTED)
    assert not can_transition(TicketStatus.PENDING_APPROVAL, TicketStatus.APPROVED)


def test_final_states():
    for new in TicketStatus:
        assert not can_transition(TicketStatus.CLOSED, new)
        assert not can_transition(TicketStatus.REJECTED, new)