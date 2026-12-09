export const ORDER_STATUSES = ["pending", "confirmed", "processing", "shipped", "delivered", "cancelled"];

// Mirrors the backend rules (utils/order_status.py). The backend is the source of truth.
export const ORDER_TRANSITIONS = {
  pending: [
    "confirmed",
    "processing",
    "shipped",
    "delivered",
    "cancelled",
  ],
  confirmed: [
    "processing",
    "shipped",
    "delivered",
    "cancelled",
  ],
  processing: [
    "shipped",
    "delivered",
    "cancelled",
  ],
  shipped: [
    "delivered",
    "cancelled",
  ],
  delivered: [],
  cancelled: [],
};

export const TICKET_STATUSES = [
  "open", "in_progress", "pending_approval", "approved", "rejected", "resolved", "closed",
];

// Mirrors utils/ticket_workflow.py
export const TICKET_TRANSITIONS = {
  open: ["in_progress", "resolved", "closed"],
  in_progress: ["resolved", "closed"],
  pending_approval: ["rejected"],
  resolved: ["closed"],
  approved: [],
  rejected: [],
  closed: [],
};

export const ACTIVE_TICKET_STATUSES = ["open", "in_progress", "pending_approval"];
export const TICKET_PRIORITIES = ["high", "medium", "low"];
export const TICKET_TYPES = ["complaint", "return", "cancellation"];
export const PAGE_SIZE = 10;