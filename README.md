# TechNest AI — AI E-Commerce Operations Agent

### Intelligent Shopping. Agentic AI. Automated E-Commerce Operations.

![Python](https://img.shields.io/badge/Python-3.13-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi)
![React](https://img.shields.io/badge/React-Frontend-61DAFB?logo=react)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-4169E1?logo=postgresql)
![Redis](https://img.shields.io/badge/Redis-Memory-DC382D?logo=redis)
![AI](https://img.shields.io/badge/AI-Multi--Agent-purple)
![RAG](https://img.shields.io/badge/RAG-Enabled-orange)
![LangGraph](https://img.shields.io/badge/Orchestration-LangGraph-5C5CFF)
![Verified Tests](https://img.shields.io/badge/Verified_CI-345_tests_per_engine-brightgreen)
![CI](https://github.com/pratik-takale/AI-E-Commerce-Operations-Agent/actions/workflows/ci.yml/badge.svg?branch=main)
![Deployment](https://img.shields.io/badge/Deployment-Portfolio_Demo-blue)

## Project Overview

TechNest AI is an AI-powered, full-stack e-commerce operations platform designed to transform traditional online shopping into an intelligent, conversational experience.

The platform integrates Generative AI, Agentic AI, Large Language Models (LLMs), Retrieval-Augmented Generation (RAG), and specialized AI agents to assist customers throughout their shopping journey.

Customers can discover products, receive personalized recommendations, check inventory, track orders, request returns, raise support tickets, and retrieve payment information through a conversational AI assistant.

The system combines AI-assisted interpretation with structured business rules, transactional REST APIs, database-backed information, and secure customer workflows. Its chat pipeline supports both a deterministic legacy orchestrator and a LangGraph StateGraph engine, selected by configuration. Sensitive actions require authorization and explicit confirmation rather than unrestricted LLM execution.

Developed as part of a six-month AI Engineering internship at Code Spyder Pvt. Ltd.

---

## Live Demo

| Resource                  | Link                                                                                      |
| ------------------------- | ----------------------------------------------------------------------------------------- |
| Live Application          | [TechNest AI](https://technest-ai-taupe.vercel.app)                                       |
| Swagger API Documentation | [FastAPI Docs](https://technest-backend-8jnn.onrender.com/docs)                           |
| GitHub Repository         | [Source Code](https://github.com/pratik-takale/AI-E-Commerce-Operations-Agent)            |
| CI/CD Pipeline            | [GitHub Actions](https://github.com/pratik-takale/AI-E-Commerce-Operations-Agent/actions) |

> This application is a portfolio demonstration using fictional catalog data and Razorpay test-mode payments. Free-tier hosting may introduce initial cold-start delays. The improvement branch has been verified in CI and locally with Docker; the newest live deployment must still be checked against the release commit.

---

## Project Highlights

| Metric                      | Details                                                |
| --------------------------- | ------------------------------------------------------ |
| Specialized AI Agents       | 5                                                      |
| Automated Backend Tests     | 345 passing tests per engine in verified CI            |
| Backend Code Coverage       | 40% verified CI baseline                               |
| RAG Recall@4                | 97.50% on 20 curated questions                         |
| Vector Embedding Dimensions | 384                                                    |
| AI Architecture             | Legacy orchestration and LangGraph StateGraph          |
| Human-in-the-Loop           | Durable approvals via PostgreSQL checkpoints and Redis |
| Knowledge Retrieval         | RAG with pgvector                                      |
| Conversation State          | Redis                                                  |
| Payment Methods             | Razorpay Test Mode and COD                             |
| Application Interfaces      | Customer Storefront and Admin Dashboard                |
| Deployment Platforms        | Render and Vercel                                      |

---

## Problem Statement

Traditional e-commerce platforms require customers to manually search products, compare specifications, check stock availability, navigate order pages, and contact customer support for assistance.

TechNest AI addresses these challenges by providing a centralized conversational assistant that understands customer requests, retrieves relevant information, and coordinates specialized AI agents to perform supported operations.

### Objectives

- Improve product discovery through intelligent recommendations.
- Reduce manual customer support interactions.
- Provide database-backed inventory and order information.
- Retrieve accurate policy information using RAG.
- Maintain contextual conversations using Redis.
- Coordinate multiple specialized AI agents.
- Protect sensitive customer and payment information.
- Automate supported e-commerce workflows through REST APIs.

---

## Multi-Agent AI Architecture

The platform uses five specialized AI agents coordinated by a central orchestrator. The agents share the same repositories, business services, permission checks and response types under both supported orchestration engines.

### 1. Product Agent

Responsible for intelligent product discovery and recommendations.

- Product search and comparison.
- Budget-based recommendations.
- Brand and category filtering.
- Cheapest and most expensive product discovery.
- Rating-based recommendations.
- RAM, processor and storage filtering.
- Gaming, programming, studying and office-use recommendations.
- Brand availability validation.
- Customer-friendly clarification for ambiguous requests.
- Context-aware product follow-ups.

### 2. Inventory Agent

Provides current inventory information from the database.

- Product availability verification.
- Available stock quantity.
- In-stock and out-of-stock responses.
- Brand and product matching.
- Context-aware availability queries.
- Polite responses for unavailable products.

### 3. Order Agent

Manages supported customer order operations.

- AI-assisted order creation.
- Order confirmation workflow.
- Latest order tracking.
- Specific order lookup.
- Recent order history.
- Order status information.
- Cancellation assistance.
- Customer ownership validation.

Sensitive order operations require confirmation and applicable business-rule validation.

### 4. Support Agent

Handles customer service and policy-related requests.

- Complaint registration.
- Damaged and incorrect product assistance.
- Support ticket creation.
- Ticket priority classification.
- Support ticket tracking.
- Return request assistance.
- Cancellation eligibility guidance.
- RAG-powered FAQ responses.
- Policy document source references.
- Customer-friendly support responses.

### 5. Payment Agent

A read-only agent responsible for financial information retrieval.

- Payment status tracking.
- Payment method identification.
- Cash on Delivery information.
- Online payment status.
- Refund status tracking.
- Return status tracking.
- Support team updates.
- Missing payment record handling.
- Strict customer ownership validation.

The Payment Agent does not autonomously execute payments or refunds.

---

## System Architecture

```mermaid
flowchart TD
    U[Customer / Administrator] --> UI[React Frontend]
    UI --> API[FastAPI REST API]

    API --> AUTH[Authentication and Authorization]
    API --> ROUTER[Orchestrator Engine Flag]
    ROUTER --> LEGACY[Legacy Python Pipeline]
    ROUTER --> GRAPH[LangGraph StateGraph]
    LEGACY --> ORCH[Shared Agents and Services]
    GRAPH --> ORCH
    ORCH --> INTENT[Intent and Context]
    INTENT --> LLM[Groq LLM Fallback]
    ORCH --> MEM[Redis Conversation and Pending Actions]
    GRAPH --> APPROVAL[Approval Graph: Interrupt and Resume]
    APPROVAL --> CP[(PostgreSQL Checkpoints)]

    ORCH --> PA[Product Agent]
    ORCH --> IA[Inventory Agent]
    ORCH --> OA[Order Agent]
    ORCH --> SA[Support Agent]
    ORCH --> PM[Payment Agent]

    PA --> DB[(PostgreSQL)]
    IA --> DB
    OA --> DB
    SA --> DB
    PM --> DB

    SA --> RAG[RAG Knowledge Retrieval]
    RAG --> EMB[Embedding Model]
    RAG --> VECTOR[pgvector]
    VECTOR --> DB
    RAG --> LLM

    API --> CHECKOUT[Checkout Services]
    CHECKOUT --> GATEWAY[Razorpay Test Gateway]
    CHECKOUT --> DB

    API --> MONITOR[Agent Monitoring]
    MONITOR --> DB
```

---

## AI Request Processing Workflow

Select the orchestration engine with `ORCHESTRATOR_ENGINE=legacy` or `ORCHESTRATOR_ENGINE=langgraph`. The legacy engine remains the default, allowing a controlled rollout without replacing agent or service implementations.

### LangGraph execution pipeline

The diagram reflects the 12-node graph and its early-exit routes. Security checks, intent interpretation, product and order context, and agent execution remain explicit rather than relying on unrestricted LLM decisions.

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
    EX --> END([End])
    UK --> END
    SG -. blocked .-> END
    CP -. resolved .-> END
    SO -. social reply .-> END
    BG -. guarded .-> END
    GU -. guidance reply .-> END
    OC -. resolved .-> END
```

See the generated [orchestrator graph](docs/ORCHESTRATOR_GRAPH.mmd) and [architecture documentation](docs/ARCHITECTURE.md).

### Durable human-in-the-loop approvals

Sensitive chat actions use an approval graph with LangGraph's `interrupt()` and `Command(resume=...)`. PostgreSQL stores persistent checkpoints, and Redis stores expiring, user-scoped pending actions.

```mermaid
flowchart TD
    A[Requested business action] --> B[Validate permission and business rules]
    B --> C[Create approval checkpoint]
    C --> D[Wait for user confirmation]
    D --> E{User decision}
    E -->|Confirm| F[Atomically claim pending action]
    F --> G[Resume approval graph]
    G --> H[Revalidate and execute through business service]
    E -->|Decline| I[Resume or discard approval]
    E -->|Expired| J[Do not execute action]
    H --> K[Discard completed checkpoint]
    I --> K
```

Action IDs and atomic Redis claims prevent stale approval requests from consuming replacement actions and reduce duplicate execution risk. This is not a claim of end-to-end exactly-once delivery across external services. Missing approval checkpoints fail closed. Expired checkpoint maintenance is a separate operational concern.

---

## Retrieval-Augmented Generation (RAG)

TechNest AI uses RAG to answer customer questions using uploaded knowledge documents instead of relying entirely on the LLM's general knowledge.

### RAG Pipeline

```mermaid
flowchart LR
    A[Policy Documents] --> B[Document Parsing]
    B --> C[Text Chunking]
    C --> D[Embedding Generation]
    D --> E[(pgvector)]

    F[Customer Question] --> G[Query Embedding]
    G --> H[Similarity Search]
    E --> H
    H --> I[Relevant Document Chunks]
    I --> J[Groq LLM]
    J --> K[Answer with Sources]
```

### Knowledge Base

- Return policy.
- Refund policy.
- Shipping policy.
- Customer support FAQ.
- Product and store-related documents.

### Retrieval Configuration

| Component           | Technology                            |
| ------------------- | ------------------------------------- |
| Embedding Library   | FastEmbed                             |
| Embedding Model     | BAAI/bge-small-en-v1.5                |
| Vector Dimensions   | 384                                   |
| Vector Database     | PostgreSQL + pgvector                 |
| Similarity Search   | Cosine Similarity                     |
| Indexing            | HNSW                                  |
| Response Generation | Groq LLM                              |
| Fallback            | Extractive responses and built-in FAQ |
| Default top K       | 4                                     |
| Minimum similarity  | 0.5                                   |

The system supports document ingestion, semantic retrieval, source references, and fallback responses when relevant policy information cannot be found.

### Measured RAG retrieval performance

A curated 20-question dataset includes 16 single-source questions and four multi-source questions. Five indexed files represent four logical policy sources because equivalent shipping PDF and TXT files are normalized during evaluation.

| Metric                  |      K=2 |      K=4 |      K=6 |
| ----------------------- | -------: | -------: | -------: |
| Recall                  |   95.00% |   97.50% |  100.00% |
| Precision               |   85.00% |   60.00% |   40.83% |
| Hit rate                |  100.00% |  100.00% |  100.00% |
| MRR                     |   1.0000 |   1.0000 |   1.0000 |
| Mean retrieval latency  | 18.74 ms | 16.64 ms | 17.37 ms |
| Fully matched questions |    18/20 |    19/20 |    20/20 |

Top K=4 is retained as a practical balance between source coverage and unnecessary context. These results measure warm local retrieval and source-label relevance; repeated chunks can inflate precision. They do not measure end-to-end answer correctness, cold-start time or production-scale performance.

Reproduce the evaluation from `backend` after indexing the demo policies:

```powershell
python -m evaluation.evaluate_rag --top-k 4
```

See [RAG evaluation methodology and limitations](docs/RAG_EVALUATION.md).

---

## Conversation Memory

Redis is used to maintain short-term conversational context.

Supported context includes:

- Previously discussed products.
- Product category and brand.
- Price preferences.
- Recent product recommendations.
- Previously discussed order IDs.
- Product availability follow-ups.
- Pending action confirmations with expiring, user-scoped action IDs.
- Durable approval state in PostgreSQL when the LangGraph engine is enabled.

Example:

Customer: Is Nova Pro available?

AI: Nova Pro is currently available.

Customer: Is it in stock?

AI: Retrieves availability using the previously discussed product context.

Advanced multi-turn preference collection and topic-change handling remain areas for further improvement.

---

## Key Application Features

### Customer Storefront

- Customer registration and login.
- Electronics product catalog.
- Product search and filtering.
- Product details and specifications.
- Shopping cart.
- Checkout and shipping address collection.
- Razorpay test-mode payments.
- Cash on Delivery.
- Order history and tracking.
- Cancellation and return assistance.
- Conversational AI shopping assistant.

### Admin Dashboard

- Dashboard overview.
- Product management.
- Inventory management.
- Customer management.
- Order management.
- Support ticket management.
- Return and refund workflows.
- Knowledge document management.
- AI agent execution monitoring.

---

## Technology Stack

| Layer                   | Technologies                                              |
| ----------------------- | --------------------------------------------------------- |
| Programming             | Python, JavaScript, SQL                                   |
| Frontend                | React.js, Vite, HTML, CSS                                 |
| Backend                 | FastAPI, REST APIs                                        |
| ORM                     | SQLAlchemy                                                |
| Database                | PostgreSQL                                                |
| Database Migrations     | Alembic                                                   |
| Cache and Memory        | Redis                                                     |
| Artificial Intelligence | Generative AI, Agentic AI                                 |
| LLM Integration         | Groq API                                                  |
| Agent Architecture      | LangGraph StateGraph and legacy multi-agent orchestration |
| Approval Persistence    | LangGraph PostgreSQL checkpointer, Redis                  |
| Intent Classification   | Rule-Based and LLM-Assisted                               |
| Knowledge Retrieval     | RAG                                                       |
| Vector Database         | pgvector                                                  |
| Embeddings              | FastEmbed, BAAI/bge-small-en-v1.5                         |
| Authentication          | JWT, Role-Based Access Control                            |
| Payments                | Razorpay Test Mode, COD                                   |
| Testing                 | pytest, pytest-cov, Ruff, Postman                         |
| Observability           | Structured JSON logs, request IDs, agent monitoring       |
| Containerization        | Docker                                                    |
| Version Control         | Git, GitHub                                               |
| CI/CD                   | GitHub Actions                                            |
| Backend Deployment      | Render                                                    |
| Frontend Deployment     | Vercel                                                    |

---

## Application Screenshots

Explore the TechNest AI interface and its intelligent
e-commerce capabilities through actual application screenshots.

### 1. TechNest AI — Homepage

A modern AI-powered shopping platform featuring intelligent
product discovery, inventory checks, order tracking,
and customer assistance.

![TechNest AI Homepage](screenshots/homepage.png)

---

### 2. Intelligent Product Recommendations

The Product Agent recommends products based on customer
requirements, budget, technical specifications, ratings,
and product availability.

**Example Query:** Recommend the best laptop for programming
under ₹50,000.

![Product Agent](screenshots/product-agent.png)

---

### 3. Intelligent Brand Validation

The assistant validates requested brands against the
available product catalog and avoids recommending
unavailable products.

**Example Query:** I want to buy an Apple MacBook under ₹60,000.
![Brand Validation](screenshots/brand-validation.webp)

---

### 4. Inventory Agent

The Inventory Agent retrieves product pricing, stock status,
and available quantities from the application database.

**Example Query:** Is Nova Pro available in stock?

![Inventory Agent](screenshots/inventory-agent.webp)

---

### 5. Payment Agent

The Payment Agent provides access to recorded payment
information, payment methods, and transaction status
for authenticated customers.

**Example Query:** What is the payment status of my latest order?

![Payment Agent](screenshots/payment-agent.png)

---

### 6. E-Commerce Product Catalog

A category-based shopping interface featuring smartphones,
laptops, tablets, audio devices, wearables, and accessories.

![Product Catalog](screenshots/product-catalog.webp)

---

### 7. Admin Dashboard — Centralized Operations Management

TechNest AI provides a centralized admin dashboard
for managing e-commerce operations through a secure,
role-based administration interface.

**Key Capabilities:**

- Dashboard analytics and business overview.
- Product and inventory management.
- Customer order management and status updates.
- Customer support and ticket management.
- RAG knowledge base and document management.
- Secure role-based access control.

![TechNest AI Admin Dashboard](screenshots/admin-dashboard.webp)

---

## Live Project Links

| Resource          | Link                                                                                 |
| ----------------- | ------------------------------------------------------------------------------------ |
| Live Application  | [Explore TechNest AI](https://technest-ai-taupe.vercel.app/)                         |
| API Documentation | [FastAPI Swagger UI](https://technest-backend-8jnn.onrender.com/docs)                |
| Source Code       | [GitHub Repository](https://github.com/pratik-takale/AI-E-Commerce-Operations-Agent) |

> TechNest AI is a portfolio demonstration featuring
> demo product data and test-mode payment integration.

## Example AI Conversations

| Customer Query                 | Expected AI Behavior                                       |
| ------------------------------ | ---------------------------------------------------------- |
| Show me the cheapest laptop    | Price-based product ranking                                |
| Best laptop for programming    | Specification-based recommendation                         |
| Laptop with 16 GB RAM          | Structured specification filtering                         |
| Apple laptop purchase          | Polite unavailable-brand response when Apple is not listed |
| Is Nova Pro available?         | Database-backed stock information                          |
| Is it in stock?                | Context-aware inventory lookup                             |
| Which one should I buy?        | Product selection guidance                                 |
| Where is my order?             | Latest customer order tracking                             |
| Show my recent orders          | Customer order history                                     |
| What is your return policy?    | RAG answer with source references                          |
| What if my product is damaged? | Informational support guidance                             |
| My product is damaged          | Complaint registration workflow                            |
| How can I cancel my order?     | Cancellation policy guidance                               |
| Cancel order #57               | Eligibility validation and confirmation                    |
| Show my support tickets        | Customer-specific support tickets                          |
| What is my payment status?     | Recorded payment information                               |
| Refund status for order #53    | Recorded refund status                                     |
| What is my return status?      | Return ticket status                                       |

Example order IDs are illustrative and depend on the authenticated customer's data.

---

## Security and Reliability

The application incorporates security controls for customer data and sensitive business operations.

- JWT-based authentication.
- Password hashing.
- Role-based authorization.
- Customer ownership validation.
- Protected administrative routes.
- Input and schema validation.
- Atomic Redis-backed rate limiting with retry information and fail-closed behavior when the rate limiter is unavailable.
- Explicit trusted-proxy allowlist; forwarded headers are not trusted by default.
- Sensitive request detection.
- Confirmation for supported order actions.
- Payment signature verification.
- Payment idempotency handling.
- Transactional order and inventory updates.
- Payment and cancellation guards.
- Read-only financial AI agent.
- Agent execution timeout handling.
- Structured agent execution logs and HTTP request IDs with the `X-Request-ID` response header.
- Stale gateway creation recovery to an `unknown` reconciliation state without blindly creating another gateway order.
- Protected approval checkpoints and a maintenance preview for expired approvals.
- Environment-based secret configuration.

These controls demonstrate practical security design but do not constitute a comprehensive production security audit. Real client IP handling requires a verified deployment-specific proxy allowlist; do not set a wildcard. Payment recovery and expired checkpoint maintenance require an appropriate operational schedule, monitoring and validation before automated production use.

---

## Project Structure

```text
AI-E-Commerce-Operations-Agent/
│
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   │   ├── orchestrator.py
│   │   │   ├── graph_orchestrator.py
│   │   │   ├── product_agent.py
│   │   │   ├── inventory_agent.py
│   │   │   ├── order_agent.py
│   │   │   ├── support_agent.py
│   │   │   └── payment_agent.py
│   │   ├── graph/
│   │   ├── middleware/
│   │   ├── api/
│   │   ├── models/
│   │   ├── repositories/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── utils/
│   ├── alembic/
│   ├── evaluation/
│   ├── scripts/
│   ├── tests/
│   ├── main.py
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── ruff.toml
│   ├── Dockerfile
│   └── .env.example
│
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── hooks/
│   │   ├── layouts/
│   │   ├── pages/
│   │   ├── services/
│   │   └── utils/
│   └── package.json
│
├── docs/
├── .github/
│   └── workflows/
├── docker-compose.yml
├── .gitignore
└── README.md
```

---

## Local Installation

### Prerequisites

- Python 3.13
- Node.js 22
- Git
- PostgreSQL with pgvector
- Redis
- Groq API key for LLM features
- Razorpay test credentials for online checkout

### 1. Clone Repository

```powershell
git clone https://github.com/pratik-takale/AI-E-Commerce-Operations-Agent.git

cd AI-E-Commerce-Operations-Agent
```

### 2. Create Virtual Environment

```powershell
python -m venv venv

.\venv\Scripts\Activate.ps1
```

### 3. Install Backend Dependencies

```powershell
cd backend

python -m pip install -r requirements-dev.txt
```

Use `requirements.txt` for runtime-only installations.

### 4. Configure Environment Variables

```powershell
Copy-Item .env.example .env
```

Configure the environment file with your own credentials.

Important configuration variables include:

```env
DATABASE_URL=your_database_url
REDIS_URL=redis://localhost:6379/0
SECRET_KEY=your_secure_random_secret
GROQ_API_KEY=your_groq_api_key
ORCHESTRATOR_ENGINE=legacy
RAG_TOP_K=4
RAG_MIN_SIMILARITY=0.5
FORWARDED_ALLOW_IPS=

RAZORPAY_ENABLED=false
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=
RAZORPAY_WEBHOOK_SECRET=
```

Refer to `.env.example` for the complete configuration.

Never commit actual API keys, database passwords or secret credentials.

### 5. Run Database Migrations

Start PostgreSQL and Redis before running migrations.

```powershell
python -m alembic upgrade head
python -m scripts.setup_graph_checkpoints
```

### 6. Start Backend

```powershell
$env:ORCHESTRATOR_ENGINE = "langgraph"
python -m uvicorn main:app --reload --no-proxy-headers
```

Backend:

http://127.0.0.1:8000

Swagger API Documentation:

http://127.0.0.1:8000/docs

### 7. Start Frontend

Open another terminal from the repository root.

```powershell
cd frontend

npm ci

$env:VITE_API_URL = "http://127.0.0.1:8000"

npm run dev
```

Frontend:

http://localhost:5173

Refer to the deployment documentation for administrator creation, demo catalog seeding, product indexing and knowledge document ingestion.

### Alternative: Docker Compose

From the repository root, ensure Docker Desktop is running and `backend/.env` exists with your local secret and optional LLM configuration. The Compose file uses its own local PostgreSQL and Redis service URLs.

```powershell
$env:ORCHESTRATOR_ENGINE = "langgraph"
docker compose --env-file backend/.env up -d --build backend
docker compose --env-file backend/.env ps
docker compose --env-file backend/.env logs --tail 80 backend
```

The updated Docker startup runs database migrations and sets up LangGraph checkpoints before launching the API as a non-root user. Local Docker startup with the LangGraph engine was verified.

```powershell
curl.exe -i http://localhost:8000/health
curl.exe -i http://localhost:8000/health/db
curl.exe -i http://localhost:8000/health/redis
```

Preserve existing database volumes and secrets during upgrades. Do not run `docker compose down -v` against a database you need to keep.

---

## Testing and Quality Assurance

### Verified CI baseline

The [verified CI run](https://github.com/pratik-takale/AI-E-Commerce-Operations-Agent/actions/runs/51567385909) on commit `ab0b3fe` completed successfully.

| Check                                      | Result               |
| ------------------------------------------ | -------------------- |
| Legacy engine                              | 345 passed in 4.81 s |
| LangGraph engine                           | 345 passed in 7.61 s |
| Backend statement coverage                 | 40% for each engine  |
| Ruff critical lint rules                   | Passed               |
| PostgreSQL migrations and checkpoint setup | Passed               |
| Frontend production build                  | Passed               |
| Test and coverage artifacts                | Uploaded             |

The two engine jobs use isolated PostgreSQL/pgvector and Redis service containers. Coverage is a starting baseline, not a guarantee of correctness. New changes, including the checkpoint cleanup utility, must be verified on the final release commit.

### Testing Areas

- AI agent execution.
- Intent classification.
- Product recommendations.
- Product specification filtering.
- Product matching.
- Brand validation.
- Conversation context.
- Order status transitions.
- Customer permissions.
- Document parsing.
- Support intent classification.
- Payment-related workflows and stale recovery.
- Graph dispatch, confirmation, decline and missing checkpoints.
- Pending action isolation and stale-action protection.
- Request ID middleware, proxy trust and Redis rate limiting.
- RAG retrieval metric calculations.
- Input validation.

### Run Backend Tests

```powershell
cd backend

$env:ORCHESTRATOR_ENGINE = "legacy"
python -m pytest tests -q

$env:ORCHESTRATOR_ENGINE = "langgraph"
python -m pytest tests -q

python -m pytest tests --cov=app --cov=evaluation --cov=main --cov-report=term-missing -q
```

### Run Dependency Checks

```powershell
python -m pip check
python -m ruff check app tests evaluation scripts main.py
```

### Build Frontend

```powershell
cd frontend

npm ci

npm run build
```

The 345-test result is a verified CI milestone, not a claim that later changes automatically pass. Re-run both engine jobs on the release commit and review the coverage reports.

---

## Deployment and CI/CD

```mermaid
flowchart LR
    A[Improvement branch] --> B[GitHub Actions]
    B --> C[Legacy: tests and coverage]
    B --> D[LangGraph: tests and coverage]
    B --> E[Frontend build]
    C --> F{Review all checks}
    D --> F
    E --> F
    F -->|Pass and approve| G[Merge to main]
    G --> H[Render backend]
    G --> I[Vercel frontend]
    H --> J[(PostgreSQL)]
    H --> K[(Redis)]
    H --> L[Live smoke tests]
    I --> L
```

| Service                        | Platform                                    |
| ------------------------------ | ------------------------------------------- |
| Frontend hosting               | Vercel                                      |
| Backend hosting                | Render                                      |
| Database and vectors           | PostgreSQL + pgvector                       |
| Conversation and approval keys | Redis                                       |
| Durable graph checkpoints      | PostgreSQL                                  |
| CI                             | GitHub Actions matrix: legacy and LangGraph |
| Test reports                   | pytest, coverage XML and HTML artifacts     |

Feature-branch pushes run CI without changing a deployment configured for `main`. Review and merge only after tests pass; then verify deployed commit, environment settings, migrations, checkpoint setup and live smoke tests. The newest improvement release has not yet been confirmed on the live Render/Vercel endpoints.

### Operational maintenance

Stale Razorpay gateway creation records can be recovered with the administrator-protected recovery endpoint or the maintenance command below. Confirm the target database and permissions before applying changes:

```powershell
python -m scripts.recover_stale_gateway --apply --limit 100
```

The recovery job marks eligible stale creation attempts as `unknown` for reconciliation, not as successful payments or new gateway requests.

The expired-approval checkpoint utility is intended for read-only preview by default. Before enabling deletion or unattended execution, validate candidate selection, Redis protection, deletion behavior and concurrency against an isolated test database. A scheduled Render cron job is optional; it is not enabled as part of the verified release baseline.

---

## Technical Challenges and Solutions

| Challenge                             | Implemented Approach                                              |
| ------------------------------------- | ----------------------------------------------------------------- |
| Understanding customer requests       | Rule-based and LLM-assisted intent classification                 |
| Managing multiple AI responsibilities | Specialized agents and central orchestration                      |
| Incorrect product recommendations     | Brand validation and structured catalog filtering                 |
| AI-generated policy inaccuracies      | RAG with retrieved document sources                               |
| Maintaining conversational context    | Redis-based session state                                         |
| Duplicate payment requests            | Idempotency handling                                              |
| Unauthorized customer data access     | Ownership validation and role-based permissions                   |
| Sensitive AI operations               | Business-rule validation, durable graph interruption and approval |
| Lost approval workflow state          | PostgreSQL checkpoint persistence and Redis action claims         |
| Uncertain payment gateway responses   | Stale-state recovery and reconciliation                           |
| Unmeasured retrieval quality          | Curated RAG evaluation with recall, precision, MRR and latency    |
| Agent execution failures              | Timeout handling and execution monitoring                         |
| Robotic customer responses            | Customer-friendly response formatting                             |
| Deployment consistency                | Dual-engine CI, database migrations and checkpoint setup          |

---

## Known Limitations and Future Improvements

TechNest AI is designed as an AI Engineering portfolio demonstration rather than a commercial production platform.

Current limitations include:

- Razorpay integration operates in test mode.
- Payment and refund responses reflect recorded database information rather than live gateway reconciliation.
- Some legacy or chatbot-created orders may not have associated payment records.
- Advanced multi-turn conversation memory requires further validation.
- Rule-based intent classification may require clarification for ambiguous requests.
- RAG accuracy depends on document quality and retrieval relevance.
- Policy document statements do not guarantee that every policy is enforced by backend business rules.
- Shipping charges, delivery serviceability, return windows and pickup scheduling require further implementation or verification.
- Free-tier hosting may introduce cold starts and resource limitations.
- Comprehensive production security, load testing and operational resilience require further work.
- The RAG benchmark is small and source-level; held-out, unanswerable and answer-quality evaluations remain future work.
- Backend coverage is approximately 40% in the verified baseline; critical failure paths deserve further tests.
- Automated payment recovery scheduling and unattended expired-checkpoint deletion have not been verified in production.
- Deployment-specific trusted proxy configuration, metrics, alerting and disaster recovery require further validation.
- Latest Render and Vercel deployment versions must be checked after release.

---

## Documentation

Detailed technical documentation is available in the `docs` directory.

| Document                                         | Description                                    |
| ------------------------------------------------ | ---------------------------------------------- |
| [Architecture](docs/ARCHITECTURE.md)             | System design and component interactions       |
| [AI Agents](docs/AI_AGENTS.md)                   | Agent orchestration and RAG architecture       |
| [API and Database](docs/API_AND_DATABASE.md)     | REST APIs and database design                  |
| [Deployment](docs/DEPLOYMENT.md)                 | Installation and deployment instructions       |
| [Security](docs/SECURITY.md)                     | Security controls and limitations              |
| [Testing](docs/TESTING.md)                       | Automated testing and release verification     |
| [RAG Evaluation](docs/RAG_EVALUATION.md)         | Measured retrieval performance and limitations |
| [LangGraph Diagram](docs/ORCHESTRATOR_GRAPH.mmd) | Generated orchestration graph                  |

---

## Skills Demonstrated

### Artificial Intelligence

- Generative AI
- Agentic AI
- Multi-Agent Systems
- LangGraph StateGraph and human-in-the-loop execution
- Durable graph checkpointing
- Large Language Model Integration
- Retrieval-Augmented Generation
- Prompt Engineering
- Semantic Search
- Vector Embeddings
- RAG retrieval evaluation (Recall@K, Precision@K, MRR, latency)
- Intent Classification
- Conversation Context Management

### Software Engineering

- Python Backend Development
- REST API Design
- Database Design
- Full-Stack Development
- Authentication and Authorization
- Transaction Management
- Automated Testing and Code Coverage
- Ruff linting
- Error Handling and Debugging

### DevOps and Deployment

- Git and GitHub
- Docker
- GitHub Actions
- CI/CD
- Database Migrations
- Cloud Deployment
- Application Monitoring and Structured Logging

---

## About the Developer

### Pratik Anil Takale

AI Engineer | Generative AI | Agentic AI | Python Developer

BBA (Computer Applications) graduate with six months of AI Engineering internship experience.

Passionate about developing intelligent AI-powered applications, integrating Large Language Models, building multi-agent systems and automating business workflows.

### Connect with Me

- GitHub: https://github.com/pratik-takale
- LinkedIn: https://www.linkedin.com/in/pratik-takale-014071319/

---

## Acknowledgement

Developed as part of my AI Engineering internship at Code Spyder Pvt. Ltd.

This project represents practical learning and hands-on implementation of artificial intelligence, software engineering, database management, API development and cloud deployment.

---

If you find this project interesting, consider giving the repository a star.

**Built by Pratik Anil Takale**
