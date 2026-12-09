# API Design

> Status: Draft v1
> Project: AI E-Commerce Operations Agent

## 1. Overview

This document defines the REST API contract between the React frontend and the FastAPI backend.

- **Base URL:** `/api/v1` (example: `https://<backend-url>/api/v1`)
- **Format:** All requests and responses use JSON
- **Naming:** Plural, lowercase resource names (`/products`, `/orders`)
- **Dates:** ISO 8601 (`2026-11-22T20:47:00Z`)
- **Interactive docs:** FastAPI Swagger UI at `/docs`
- **Testing:** Postman collection stored in `docs/postman/`

## 2. Authentication

- Users log in and receive a JWT access token.
- Every protected request sends the header `Authorization: Bearer <token>`.
- The token carries `user_id` and `role` (`customer` or `admin`).
- All `/admin/*` endpoints require the `admin` role.
- Customers can access only their own orders, complaints and chat sessions.

Example:

```json
POST /api/v1/auth/login
{
  "email": "user@example.com",
  "password": "secret123"
}
```

```json
200 OK
{
  "access_token": "eyJhbGciOi...",
  "token_type": "bearer",
  "user": { "id": 7, "name": "Amit", "role": "customer" }
}
```

## 3. Endpoints

### 3.1 Auth

| Method | Path             | Auth   | Purpose                  |
| ------ | ---------------- | ------ | ------------------------ |
| POST   | `/auth/register` | Public | Create a new account     |
| POST   | `/auth/login`    | Public | Log in and get a token   |
| GET    | `/auth/me`       | User   | Get current user profile |

### 3.2 Chat

| Method | Path                          | Auth     | Purpose                               |
| ------ | ----------------------------- | -------- | ------------------------------------- |
| POST   | `/chat/message`               | Customer | Send a message to the agents          |
| GET    | `/chat/sessions/{id}/history` | Customer | Get conversation history of a session |

### 3.3 Products

| Method | Path                  | Auth   | Purpose                                     |
| ------ | --------------------- | ------ | ------------------------------------------- |
| GET    | `/products`           | Public | List products (pagination, category filter) |
| GET    | `/products/search?q=` | Public | Search products by keyword, category, price |
| GET    | `/products/{id}`      | Public | Get one product                             |
| POST   | `/products`           | Admin  | Create a product                            |
| PUT    | `/products/{id}`      | Admin  | Update a product                            |
| DELETE | `/products/{id}`      | Admin  | Delete a product                            |

### 3.4 Inventory

| Method | Path                      | Auth  | Purpose                  |
| ------ | ------------------------- | ----- | ------------------------ |
| GET    | `/inventory/{product_id}` | User  | Check stock of a product |
| PATCH  | `/inventory/{product_id}` | Admin | Update stock quantity    |

### 3.5 Orders

| Method | Path            | Auth                      | Purpose                                            |
| ------ | --------------- | ------------------------- | -------------------------------------------------- |
| GET    | `/orders/my`    | Customer                  | List my orders                                     |
| GET    | `/orders/{id}`  | Customer (own order only) | Get one order with shipment details                |
| GET    | `/admin/orders` | Admin                     | List all orders (filter by status, date, customer) |

### 3.6 Cancellations

| Method | Path                        | Auth     | Purpose                        |
| ------ | --------------------------- | -------- | ------------------------------ |
| POST   | `/orders/{id}/cancel`       | Customer | Request order cancellation     |
| GET    | `/admin/cancellations`      | Admin    | List all cancellation requests |
| PATCH  | `/admin/cancellations/{id}` | Admin    | Approve or reject a request    |

### 3.7 Complaints

| Method | Path                     | Auth     | Purpose                                    |
| ------ | ------------------------ | -------- | ------------------------------------------ |
| POST   | `/complaints`            | Customer | Raise a complaint                          |
| GET    | `/admin/complaints`      | Admin    | List all complaints                        |
| PATCH  | `/admin/complaints/{id}` | Admin    | Update status, priority, assignee or reply |

### 3.8 Monitoring

| Method | Path                | Auth  | Purpose                                        |
| ------ | ------------------- | ----- | ---------------------------------------------- |
| GET    | `/admin/stats`      | Admin | Orders today, open complaints, low-stock count |
| GET    | `/admin/agent-logs` | Admin | Agent action logs (filter by agent, date)      |

## 4. Request and Response Examples

### 4.1 Send chat message

```json
POST /api/v1/chat/message
Authorization: Bearer <token>

{
  "session_id": "a3f9c1e2",
  "message": "Track my order #1042"
}
```

```json
200 OK
{
  "session_id": "a3f9c1e2",
  "reply": "Your order #1042 has been shipped and should arrive by 25 Nov.",
  "agent_used": "order_tracking",
  "actions_taken": [
    {
      "tool": "get_order",
      "args": { "order_id": 1042 },
      "status": "success"
    }
  ],
  "created_at": "2026-11-22T20:50:00Z"
}
```

If `session_id` is empty on the first message, the server creates one and returns it.

### 4.2 Search products

```json
GET /api/v1/products/search?q=headphones&max_price=5000

200 OK
{
  "items": [
    {
      "id": 12,
      "name": "BoomBeat Wireless Headphones",
      "price": 3499.00,
      "category": "Audio",
      "in_stock": true
    }
  ],
  "total": 1,
  "page": 1
}
```

### 4.3 Check stock

```json
GET /api/v1/inventory/12

200 OK
{
  "product_id": 12,
  "quantity": 25,
  "in_stock": true,
  "low_stock": false
}
```

### 4.4 Update inventory (admin)

```json
PATCH /api/v1/inventory/12
Authorization: Bearer <admin-token>

{
  "quantity": 40,
  "reorder_level": 10
}
```

```json
200 OK
{
  "product_id": 12,
  "quantity": 40,
  "reorder_level": 10,
  "low_stock": false
}
```

### 4.5 Get order

```json
GET /api/v1/orders/1042

200 OK
{
  "id": 1042,
  "status": "shipped",
  "total_amount": 3499.00,
  "items": [
    { "product_id": 12, "name": "BoomBeat Wireless Headphones", "quantity": 1, "unit_price": 3499.00 }
  ],
  "shipment": {
    "carrier": "MockExpress",
    "tracking_number": "MX123456",
    "status": "in_transit",
    "eta": "2026-11-25"
  },
  "created_at": "2026-11-20T10:15:00Z"
}
```

### 4.6 Request cancellation

```json
POST /api/v1/orders/1042/cancel

{
  "reason": "Ordered by mistake"
}
```

```json
201 Created
{
  "request_id": 55,
  "order_id": 1042,
  "status": "pending_approval"
}
```

### 4.7 Approve or reject cancellation (admin)

```json
PATCH /api/v1/admin/cancellations/55

{
  "status": "approved",
  "admin_note": "Approved before dispatch."
}
```

```json
200 OK
{
  "request_id": 55,
  "order_id": 1042,
  "status": "approved",
  "order_status": "cancelled"
}
```

### 4.8 Raise complaint

```json
POST /api/v1/complaints

{
  "order_id": 1042,
  "subject": "Damaged item",
  "description": "Screen cracked on arrival"
}
```

```json
201 Created
{
  "ticket_id": 301,
  "status": "open",
  "priority": "medium"
}
```

### 4.9 Update complaint (admin)

```json
PATCH /api/v1/admin/complaints/301

{
  "status": "resolved",
  "priority": "high",
  "reply": "Replacement shipped."
}
```

```json
200 OK
{
  "ticket_id": 301,
  "status": "resolved",
  "updated_at": "2026-11-22T21:00:00Z"
}
```

### 4.10 Admin stats

```json
GET /api/v1/admin/stats

200 OK
{
  "orders_today": 18,
  "open_complaints": 4,
  "pending_cancellations": 2,
  "low_stock_products": 5
}
```

## 5. Standard Error Format

All errors use the same shape so the frontend can handle them in one place.

```json
{
  "error": {
    "code": "ORDER_NOT_FOUND",
    "message": "Order not found",
    "details": null
  }
}
```

Common error codes:

| Code                 | Meaning                                  |
| -------------------- | ---------------------------------------- |
| `VALIDATION_ERROR`   | Input failed validation                  |
| `UNAUTHORIZED`       | Missing or invalid token                 |
| `FORBIDDEN`          | Role not allowed                         |
| `ORDER_NOT_FOUND`    | Order missing or not owned by the user   |
| `PRODUCT_NOT_FOUND`  | Product does not exist                   |
| `CANCEL_NOT_ALLOWED` | Order status does not allow cancellation |
| `LLM_UNAVAILABLE`    | LLM provider failed or timed out         |
| `RATE_LIMITED`       | Too many requests                        |

## 6. HTTP Status Codes

| Code | Meaning               | When used                                                     |
| ---- | --------------------- | ------------------------------------------------------------- |
| 200  | OK                    | Successful read or update                                     |
| 201  | Created               | New resource created                                          |
| 400  | Bad Request           | Invalid operation (for example, cancelling a delivered order) |
| 401  | Unauthorized          | Token missing or invalid                                      |
| 403  | Forbidden             | User role lacks permission                                    |
| 404  | Not Found             | Resource missing (also used for another user's order)         |
| 422  | Unprocessable Entity  | Request body failed validation                                |
| 429  | Too Many Requests     | Rate limit exceeded                                           |
| 500  | Internal Server Error | Unexpected server error                                       |
| 503  | Service Unavailable   | LLM provider unavailable                                      |

Note: another customer's order returns 404, not 403, so the existence of the order is not revealed.

## 7. Communication Flow

Example: customer sends "Track my order #1042".

1. React sends `POST /chat/message` with `session_id` and `message`.
2. FastAPI verifies the JWT and extracts `user_id`.
3. FastAPI loads the session history from Redis.
4. The Supervisor Agent classifies the intent as `order_tracking`.
5. The Order Tracking Agent calls the tool `get_order(order_id, user_id)`.
6. The service layer queries PostgreSQL using both `order_id` and `user_id`.
7. The tool result is passed to the LLM, which writes the reply.
8. The updated conversation is saved to Redis and the agent log is saved to PostgreSQL.
9. FastAPI returns the JSON reply to React.

## 8. Sequence Diagram

Flow: "Track my order #1042"

```mermaid
sequenceDiagram
  participant C as React Chat
  participant A as FastAPI
  participant R as Redis
  participant S as Supervisor
  participant O as Order Agent
  participant D as PostgreSQL
  participant L as LLM

  C->>A: POST /chat/message
  A->>A: Verify JWT
  A->>R: Load session
  R-->>A: History
  A->>S: message + history
  S->>L: Classify intent
  L-->>S: order_tracking
  S->>O: Handle request
  O->>D: get_order(1042, user_id)
  D-->>O: Order data
  O->>L: Compose reply
  L-->>O: Reply text
  O-->>A: reply + actions
  A->>R: Save session
  A->>D: Save agent log
  A-->>C: 200 JSON reply
```

## 9. Sequence Diagram: Cancellation with Admin Approval

Flow: customer cancels a shipped order (human-in-the-loop).

```mermaid
sequenceDiagram
  participant C as Customer Chat
  participant A as FastAPI
  participant S as Support Agent
  participant D as PostgreSQL
  participant AD as Admin Dashboard

  C->>A: "Cancel order #1042"
  A->>S: Route to Support Agent
  S->>D: Check order status
  D-->>S: status = shipped
  S->>D: Create cancellation_request (pending_approval)
  S-->>A: Request created
  A-->>C: "Request 55 sent to admin for approval"
  AD->>A: PATCH /admin/cancellations/55 (approved)
  A->>D: Update request and order status to cancelled
  A->>D: Restore stock quantity
  A-->>AD: 200 OK
```

## 10. Traceability

| Use Case                    | Endpoint(s)                                 |
| --------------------------- | ------------------------------------------- |
| CU-01 Ask product question  | `POST /chat/message`                        |
| CU-02 Search products       | `GET /products/search`                      |
| CU-03 Check stock           | `GET /inventory/{product_id}`               |
| CU-04 Track order           | `GET /orders/{id}`, `POST /chat/message`    |
| CU-05 Request cancellation  | `POST /orders/{id}/cancel`                  |
| CU-06 Raise complaint       | `POST /complaints`                          |
| AD-01 Manage products       | `POST/PUT/DELETE /products`                 |
| AD-02 Update inventory      | `PATCH /inventory/{product_id}`             |
| AD-03 View all orders       | `GET /admin/orders`                         |
| AD-04 Handle complaints     | `GET/PATCH /admin/complaints`               |
| AD-05 Approve cancellations | `PATCH /admin/cancellations/{id}`           |
| AD-06 Monitor operations    | `GET /admin/stats`, `GET /admin/agent-logs` |

## 11. Implementation Notes (Day 4)

- Products: `GET/POST /products`, `GET/PUT/DELETE /products/{id}`
- `GET /products` filters: `category`, `q`, `min_price`, `max_price`, `in_stock`, `page`, `page_size`
- Inventory: `GET/PATCH /inventory/{product_id}`
- DELETE is a soft delete (`is_active = false`).
- Admin-only protection will be added with authentication; until then these endpoints are open (development only).
- Errors currently use FastAPI's default `{"detail": "..."}` format.

## 12. Implementation Notes

- Orders: `POST /orders`, `GET /orders/{id}`, `GET /orders/user/{user_id}`,
  `PATCH /orders/{id}/status`, `POST /orders/{id}/cancel`
- `user_id` is sent in the body until authentication is added.
- Order total is calculated on the backend from database prices.
- Order creation, item creation and stock deduction run in one transaction
  with row locks on inventory.
- Business errors use `{"detail": {"code": "...", "message": "..."}}`.

### Cancellation rules

| Order status         | Result                                                                                                      |
| -------------------- | ----------------------------------------------------------------------------------------------------------- |
| pending, confirmed   | Cancelled immediately, stock restored                                                                       |
| processing, shipped  | Cancellation request (support_tickets, `pending_approval`); admin approves via status update to `cancelled` |
| delivered            | Rejected: 400 `CANCEL_NOT_ALLOWED`; use return/refund                                                       |
| cancelled            | Rejected: 400 `ALREADY_CANCELLED`                                                                           |
| request already open | Rejected: 400 `CANCELLATION_ALREADY_REQUESTED`                                                              |

Status flow: pending -> confirmed -> processing -> shipped -> delivered.
Cancelled is allowed from every state except delivered. Delivered and
cancelled are final.

## 13. Implementation Notes

- Auth: `POST /auth/register` (customer only), `POST /auth/login`, `GET /auth/me`
- Token: JWT (HS256), expires in 60 minutes, sent as `Authorization: Bearer <token>`
- Role is always read from the database, never trusted from the token
- Public: product list and details. Logged-in: inventory read, orders, chat.
- Admin only: product create/update/delete, inventory update, order status update
- `user_id` for orders comes from the token (removed from the request body)
- A customer requesting another customer's order gets 404; admin-only endpoints return 403
- 401 = not authenticated, 403 = authenticated but not allowed, 429 = rate limited
- Chat: `POST /chat/message`, `GET /chat/sessions/{id}/history`, `DELETE /chat/sessions/{id}`
- Rate limits: auth 5/min per IP, chat 20/min per user

## Support Agent

Support endpoints live under `/api/v1/support` (they replace the earlier `/complaints` idea).
Tickets are stored in `support_tickets` with `ticket_type` = complaint | return | cancellation.

| Method | Path                          | Auth       | Purpose                                       |
| ------ | ----------------------------- | ---------- | --------------------------------------------- |
| POST   | `/support/message`            | User       | Natural language message to the Support Agent |
| POST   | `/support/tickets`            | User       | Create a complaint or return ticket           |
| GET    | `/support/tickets`            | User       | My tickets                                    |
| GET    | `/support/tickets/{id}`       | User (own) | Ticket status                                 |
| GET    | `/support/admin/tickets`      | Admin      | Work queue (high priority first)              |
| PATCH  | `/support/admin/tickets/{id}` | Admin      | Update status, priority, reply                |

### Agent intents

complaint, return_product, cancel_order, ticket_status, faq, unknown.
Questions ("how do I cancel...") get an FAQ answer and never trigger an action.

### Priority rules

- High: damaged, broken, wrong item, not arrived/received, fraud, double charge, urgent,
  or a complaint about an order of 50000 or more.
- Low: feedback and suggestions. Medium: everything else.

### Ticket workflow

open -> in_progress -> resolved -> closed. Resolved and rejected tickets need an admin reply.
Resolved tickets cannot be reopened. Cancellation tickets start as pending_approval and are
approved by cancelling the order (status update), or rejected through the ticket endpoint.

### Automation

- Priority is classified automatically.
- One active ticket per customer, order and ticket type (duplicates return the existing ticket).
- Returns are accepted only for delivered orders.
- Cancellation uses the same rules as `POST /orders/{id}/cancel`.

## : Orchestrator

`POST /api/v1/chat/message` now runs the orchestrator.

Response fields: `reply`, `agent_used` (for example `inventory+order`), `intents`, `steps`
(agent, intent, status, message, data, latency_ms), `requires_confirmation`, `notes`.

Step statuses: success, needs_info, needs_confirmation, rejected, error, timeout, skipped.

| Intent                                                      | Agent     |
| ----------------------------------------------------------- | --------- |
| product_search                                              | Product   |
| stock_check                                                 | Inventory |
| order_create, order_track                                   | Order     |
| order_cancel, complaint, return_request, ticket_status, faq | Support   |

Rules:

- One message can contain up to 3 intents; they run in message order.
- Placing and cancelling orders need confirmation: the agent validates permission,
  ownership, stock and cancellation rules, shows a summary, and runs only after the user
  replies `confirm`. Pending actions live in Redis for 5 minutes; `confirm` runs them once.
- Admin accounts cannot place or cancel orders in chat.
- Each agent runs with a timeout (`AGENT_TIMEOUT_SECONDS`) in its own database session.
- Every agent result is validated before it is returned.
- Unknown messages get a help reply; a message with only a product name shows product details.

## RAG

| Method | Path                  | Auth  | Purpose                                                |
| ------ | --------------------- | ----- | ------------------------------------------------------ |
| POST   | `/documents/upload`   | Admin | Upload PDF, TXT or MD (multipart: file, title, source) |
| GET    | `/documents`          | Admin | List documents with chunk counts                       |
| DELETE | `/documents/{doc_id}` | Admin | Delete a document and its chunks                       |
| POST   | `/documents/search`   | Admin | Raw semantic search with similarity scores (debugging) |
| POST   | `/documents/ask`      | User  | Answer a question from the documents, with sources     |

Chat: FAQ questions (for example "What is your return policy?") are answered from the documents
by the Support Agent. Step data contains `sources` and `mode`.

Upload limits: 5 MB, 100 PDF pages, 400 chunks. Duplicate files (same SHA-256) return 409.
Modes: `llm` (ANTHROPIC_API_KEY set), `extractive` (no key or LLM failure), `not_found`, `unavailable`, `disabled`.

## 17. Conversation memory

| Method | Path                                        | Auth       | Purpose                                                           |
| ------ | ------------------------------------------- | ---------- | ----------------------------------------------------------------- |
| POST   | `/chat/message`                             | User       | Send a message; creates a conversation when `session_id` is empty |
| POST   | `/chat/conversations`                       | User       | Create an empty conversation                                      |
| GET    | `/chat/conversations`                       | User       | My conversations (newest first)                                   |
| GET    | `/chat/conversations/{session_id}/messages` | User (own) | Chat history; `limit` and `before_id` cursor                      |
| DELETE | `/chat/conversations/{session_id}`          | User (own) | Delete a conversation and its messages                            |

- History is stored in PostgreSQL (`conversations`, `messages`). Redis keeps short-term memory
  (last 20 messages, last product ids, pending confirmations) with a 30 minute sliding expiry.
- When Redis memory expires, the next message restores it from the database.
- Another user's conversation returns 404 (admins cannot read other users' chats).
- Limits: 10 messages and about 1500 tokens passed as context, 600 characters per message,
  200 messages per conversation, 50 conversations per user.
- Follow-ups understood: "cheapest", "most expensive", "the second/last one", "it", "its price".
- `ChatReply.context_messages` shows how many earlier messages were passed as context.

## 18. Admin dashboard endpoints

| Method | Path                | Auth  | Purpose                                                                   |
| ------ | ------------------- | ----- | ------------------------------------------------------------------------- |
| GET    | `/admin/stats`      | Admin | Revenue, orders by status, stock, ticket and cancellation counts          |
| GET    | `/admin/orders`     | Admin | All orders; filters `status`, `q` (order number, name, email); pagination |
| GET    | `/admin/customers`  | Admin | Customers with order count and total spent; search `q`                    |
| GET    | `/admin/inventory`  | Admin | Stock of all products; filters `q`, `stock` (low, out, ok)                |
| GET    | `/admin/categories` | Admin | Distinct product categories                                               |

## 19. Implementation Notes (Day 12): Electronics catalog

- `GET /products` filters: category, subcategory, brand, q, min_price, max_price, min_rating, in_stock;
  sort: relevance, price_asc, price_desc, rating, discount, newest.
- `GET /products/facets?category=` returns categories, brands, subcategories and the price range with counts.
- `GET /products/{id}/related` returns similar products from the same category.
- Product fields added: brand, subcategory, image_url, mrp, discount_percent, rating, rating_count,
  warranty_months, specs, highlights.
- 150 demo products (fictional brands) are created by `scripts/seed_catalog.py`; all are flagged `is_demo`.

## 22. Monitoring

- Every chat message writes one `agent_logs` row per agent step (agent, intent, status, step latency,
  total message time, error type, meta.mode). A reply without agent steps is logged for `orchestrator`.
- Message text is never stored. Logs older than `AGENT_LOG_RETENTION_DAYS` (30) are deleted at startup
  and by `scripts/purge_agent_logs.py`. Logging runs in the background and never blocks or breaks chat.
- `GET /admin/monitoring/summary?hours=` (1 to 720): messages, failures, average and P95 time, per agent,
  per intent, outcomes and timeline.
- `GET /admin/monitoring/logs?hours=&status=&agent=&page=`: `status=failures` means error or timeout.
