# API and database

The live OpenAPI schema at https://technest-backend-8jnn.onrender.com/docs is the authoritative endpoint reference for the deployed version. Use local `/docs` for the current branch. Route groups cover authentication, products, inventory, orders, chat, support, payments, documents, administration and monitoring. Exact prefixes, request bodies and response models should be taken from that schema rather than inferred from this overview.

## Core data relationships

| Entity | Purpose |
|---|---|
| User | Identity and customer/admin role |
| Product | Catalog, price, category, specifications and rating |
| Inventory | Product stock quantity |
| Order / OrderItem | Customer purchase, line items, recorded prices and status |
| Payment | Method, amount, gateway references, payment/refund state and idempotency |
| SupportTicket | Complaint, return or cancellation request and admin response |
| Document / chunks | Policy content and retrieval embeddings |
| Agent logs | Agent execution, status, latency and error information |

## Business workflows

Orders progress through pending, confirmed, processing, shipped and delivered states, with cancellation governed by transition and payment rules. COD and online payments have different settlement conditions. Online payment verification checks gateway evidence; a frontend success callback alone is insufficient. Returns require eligible delivered orders and administrative processing. Refund and return completion are separate operations.

Legacy orders may lack payment records. Chat-created orders and checkout-created orders should be tested separately for consistent payment behavior. Schema migrations are managed with Alembic; avoid manual destructive changes to deployed data.
