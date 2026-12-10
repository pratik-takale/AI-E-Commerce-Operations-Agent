from enum import Enum


class TicketType(str, Enum):
    COMPLAINT = "complaint"
    RETURN = "return"
    CANCELLATION = "cancellation"


class TicketPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class TicketStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    PENDING_APPROVAL = "pending_approval"   # cancellation tickets only
    APPROVED = "approved"                   # set when the order is cancelled
    REJECTED = "rejected"
    RESOLVED = "resolved"
    CLOSED = "closed"


# Tickets that still need work (used for duplicate detection and priority changes)
ACTIVE_STATUSES: set[str] = {
    TicketStatus.OPEN.value,
    TicketStatus.IN_PROGRESS.value,
    TicketStatus.PENDING_APPROVAL.value,
}

# Allowed status changes. Resolved tickets cannot be reopened: the customer raises a new one.
ALLOWED_TRANSITIONS: dict[TicketStatus, set[TicketStatus]] = {
    TicketStatus.OPEN: {TicketStatus.IN_PROGRESS, TicketStatus.RESOLVED, TicketStatus.CLOSED},
    TicketStatus.IN_PROGRESS: {TicketStatus.RESOLVED, TicketStatus.CLOSED},
    # Approval happens by cancelling the order (stock must be restored), so only rejection is allowed here
    TicketStatus.PENDING_APPROVAL: {TicketStatus.REJECTED},
    TicketStatus.RESOLVED: {TicketStatus.CLOSED},
    TicketStatus.APPROVED: set(),
    TicketStatus.REJECTED: set(),
    TicketStatus.CLOSED: set(),
}


def can_transition(current: TicketStatus, new: TicketStatus) -> bool:
    return new in ALLOWED_TRANSITIONS[current]


RETURN_TRANSITIONS: dict[
    TicketStatus, set[TicketStatus]
] = {
    TicketStatus.OPEN: {
        TicketStatus.IN_PROGRESS,
        TicketStatus.REJECTED,
    },

    TicketStatus.IN_PROGRESS: {
        TicketStatus.REJECTED,
    },

    TicketStatus.PENDING_APPROVAL: set(),

    TicketStatus.APPROVED: set(),

    TicketStatus.REJECTED: set(),

    TicketStatus.RESOLVED: {
        TicketStatus.CLOSED,
    },

    TicketStatus.CLOSED: set(),
}


def can_return_transition(
    current: TicketStatus,
    new: TicketStatus,
) -> bool:
    return new in RETURN_TRANSITIONS[current]
