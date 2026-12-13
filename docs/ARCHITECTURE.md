# System architecture

TechNest AI separates the React presentation layer, FastAPI routes, agent orchestration, business services, repositories and persistent data. The browser calls REST APIs; business rules and authorization belong on the server.

## Request lifecycle

1. Authenticate the request and validate its input.
2. For chat, identify intent and extract entities such as product, category, price and order ID.
3. Route the request to the relevant specialized agent, using conversation state when appropriate.
4. Retrieve catalog, order or policy evidence through services and repositories.
5. Validate actions and return structured results to the frontend.
6. Record agent execution information and update permitted conversation context.

## Data and state

PostgreSQL stores users, catalog, inventory, orders, payments, tickets, documents and agent logs. Redis supports short-lived conversation context, pending confirmations, caching and rate limiting. Durable financial state must not depend on Redis.

## Transaction boundaries

Order creation validates products, locks inventory, calculates prices on the server and updates stock within a database transaction. Checkout and payment services handle external gateway calls separately from local transaction state. External payment operations can have uncertain outcomes and require reconciliation.

## Design decisions

- Structured catalog filters are preferred for numeric constraints; semantic retrieval helps descriptive discovery.
- Agents delegate business mutations to services rather than inventing transaction outcomes.
- Explicit customer confirmation is required for chat order creation; payment and refund actions are not delegated to an autonomous LLM.
- Custom Python orchestration is documented here; use of LangGraph as an executing workflow engine is not established.
