# System architecture — TechNest AI

TechNest AI separates the React presentation layer, FastAPI routes, agent orchestration, business services, repositories and persistent data. The browser calls REST APIs; business rules and authorization belong on the server.

## Component architecture

```mermaid
flowchart TD
    UI[React storefront and admin dashboard] --> API[FastAPI REST API]
    API --> AUTH[Authentication and authorization]
    API --> FLAG[Orchestrator engine flag]
    FLAG --> LEGACY[Legacy Python orchestrator]
    FLAG --> GRAPH[LangGraph StateGraph]
    LEGACY --> AGENTS[Product, inventory, order, support and payment agents]
    GRAPH --> AGENTS
    AGENTS --> SVC[Business services and repositories]
    SVC --> DB[(PostgreSQL)]
    SVC --> REDIS[(Redis)]
    AGENTS --> RAG[RAG retrieval and source references]
    RAG --> VEC[pgvector cosine similarity]
    VEC --> DB
    RAG --> LLM[Groq LLM or extractive fallback]
    GRAPH --> APPROVAL[Approval graph]
    APPROVAL --> CHECKPOINT[(PostgreSQL checkpoints)]
    APPROVAL --> REDIS
    API --> PAYMENT[Payment and checkout services]
    PAYMENT --> DB
    PAYMENT --> GATEWAY[Razorpay test gateway]
    API --> OBS[Request IDs, structured logs and agent monitoring]
    OBS --> DB
```

## Request lifecycle

1. Authenticate the request and validate input, ownership and role where applicable.
2. For chat, normalize the message, detect intent and extract entities such as product, category, price and order ID.
3. Resolve conversation state, apply safety guards and route to specialized agents.
4. Retrieve catalog, order, payment or policy evidence through repositories and services.
5. Validate any requested mutation and require explicit confirmation for supported sensitive actions.
6. Execute permitted operations in business services and return structured results to the frontend.
7. Record agent execution information, request ID and permitted conversation context.

## Orchestrator graph (LangGraph)

The chat pipeline can run as a LangGraph state machine. Set `ORCHESTRATOR_ENGINE=langgraph` to enable it or `ORCHESTRATOR_ENGINE=legacy` to retain the original orchestrator (the default). Both share the same agents, services, repositories and result types. Deterministic checks govern routing and permissions; the LLM-assisted fallback is restricted to supported read-only intents. Specialized agents can also use LLM-assisted response generation where appropriate without delegating transactional authorization to the model.

The following graph reflects the checked-in 12-node execution topology, including conditional early exits. See [the generated graph](ORCHESTRATOR_GRAPH.mmd) for the original export.

```mermaid
flowchart TD
    START([Start]) --> SG[security_guard]
    SG --> CP[check_pending]
    CP --> SO[social]
    SO --> UN[understand]
    UN --> BG[brand_guard]
    BG --> GU[guidance]
    GU --> OC[order_context]
    OC --> PF[product_flow]
    PF --> LF[llm_fallback]
    LF --> PM[payment_memory]
    PM --> EX[execute]
    PM --> UK[unknown_reply]
    SG -. blocked .-> END([End])
    CP -. resolved .-> END
    SO -. social reply .-> END
    BG -. guarded .-> END
    GU -. guidance reply .-> END
    OC -. resolved .-> END
    EX --> END
    UK --> END
```

## Durable human-in-the-loop approvals

The approval graph is separate from the request routing graph. LangGraph's `interrupt()` pauses the approval workflow; `Command(resume=...)` resumes it on confirm or decline. PostgreSQL persists the graph checkpoint; Redis stores the short-lived, user-scoped pending action with a unique action ID.

```mermaid
flowchart TD
    A[Proposed sensitive action] --> B[Validate role and business rules]
    B --> C[Create approval checkpoint and pending action]
    C --> D[Interrupt awaiting user decision]
    D --> E{Confirm, decline or expiry}
    E -->|Confirm| F[Atomically claim matching Redis action]
    F --> G[Resume approval checkpoint]
    G --> H{Approval valid?}
    H -->|Yes| I[Execute through business service]
    H -->|No| J[Reject action]
    E -->|Decline| K[Discard or resume as declined]
    E -->|Expired| L[Do not execute]
    I --> M[Discard checkpoint]
    J --> M
    K --> M
```

- Unique action IDs prevent stale ID-bound claims from consuming replacement actions.
- Atomic claim/delete prevents the same pending Redis action from being consumed twice.
- Missing or invalid approval checkpoints fail closed rather than authorizing a business mutation.
- The legacy engine still supports Redis-based confirmations.
- A pending action expires in Redis; its PostgreSQL checkpoint can outlive it. The cleanup utility defaults to a conservative preview. Unattended deletion remains pending isolated integration and concurrency tests.
- These protections do not establish end-to-end exactly-once execution across PostgreSQL, Redis and external gateway calls. Business services must retain their own transaction and idempotency safeguards.

## Data and state

| Storage | Responsibilities |
| --- | --- |
| PostgreSQL | Users, catalog, inventory, orders, payments, tickets, documents and agent logs |
| pgvector | Document and product embeddings; semantic nearest-neighbor retrieval |
| Redis | Short-lived conversation context, pending actions, caching and atomic rate-limit counters |
| PostgreSQL checkpoint tables | Durable approval graph state, separate from order and payment records |

Durable financial state must not depend on Redis. Redis unavailability is handled explicitly; rate limiting fails closed rather than silently allowing unlimited requests.

## RAG retrieval

Policy documents are parsed, chunked and embedded with FastEmbed and BAAI/bge-small-en-v1.5 (384 dimensions). pgvector retrieves cosine-similar chunks created by the active embedding model. The default evaluation configuration uses top K=4 and a minimum similarity of 0.5. The response includes sources, with extractive fallback if answer generation is unavailable.

Measured local retrieval baseline on 20 curated questions: Recall@4 97.50%, Precision@4 60.00%, Hit Rate@4 100%, MRR@4 1.0000 and mean warm retrieval latency 16.64 ms. Equivalent shipping PDF/TXT sources are normalized. These source-level relevance metrics do not establish answer correctness or production performance. See [RAG evaluation](RAG_EVALUATION.md).

## Transaction boundaries and payment recovery

Order creation validates products, locks inventory, calculates prices on the server and updates stock within a database transaction. Checkout and payment services handle external gateway calls separately from local transaction state. External payment operations can have uncertain outcomes and require reconciliation.

Stale Razorpay order creation attempts with the appropriate pending state are recovered to `unknown` for administrator review rather than retried blindly. Candidate state is revalidated with database locking. The administrator-protected recovery endpoint and bounded maintenance script support recovery; a hosted schedule is not enabled in the verified baseline.

The read-only payment agent retrieves recorded transaction information and does not autonomously charge or refund customers.

## Observability and access controls

- Request-context middleware assigns a request ID and returns it as `X-Request-ID`.
- Structured JSON HTTP logs carry route, status code and request duration; agent monitoring records execution information.
- Authentication, role and ownership checks protect administrative routes and customer-specific resources.
- Rate limiting uses Redis counters and atomic expiry initialization. Forwarded headers are trusted only from a configured allowlist; actual hosting ingress ranges must be verified.
- Secrets and gateway credentials stay in environment configuration.

## Design decisions and trade-offs

| Decision | Rationale / trade-off |
| --- | --- |
| Feature-flagged graph rollout | Preserve the working legacy path and run the same regression suite against both engines. |
| Business logic outside AI graph nodes | Centralize transaction rules, authorization and validation in testable services. |
| Deterministic guards before LLM fallback | Permit supported language interpretation without unrestricted mutation. |
| PostgreSQL checkpoints plus Redis claims | Persist approval state while keeping bounded, expiring pending actions; cross-store failures still require explicit handling. |
| Structured catalog filters before semantic search | Preserve numeric specification accuracy; semantic retrieval helps descriptive discovery. |
| Quarantine uncertain payment outcomes | Avoid unsafe retries at the cost of requiring reconciliation. |
| Measured RAG baseline | Enable reproducible comparisons without claiming universal retrieval or answer quality. |
| Fail-closed rate limiting | Prefer protecting sensitive routes during Redis outages, at an availability cost. |

## Verification and limitations

Verified GitHub Actions baseline (commit `ab0b3fe`): 345 passing tests per engine, 40% statement coverage, successful migrations, checkpoint setup, Ruff and frontend build. Docker startup with LangGraph was also verified locally. This is a portfolio demonstration with test-mode payments, not a claim of production readiness. Production proxy trust, scheduled recovery, unattended checkpoint deletion, load testing, disaster recovery and the final live deployment require further verification.
