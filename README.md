# TechNest AI — AI E-Commerce Operations Agent

An AI-powered electronics storefront and operations platform that combines conversational shopping, specialized agents, retrieval-augmented generation (RAG), and transactional REST APIs.

## Live demo

- [Storefront](https://technest-ai-taupe.vercel.app)
- [Backend API documentation](https://technest-backend-8jnn.onrender.com/docs)
- [Source repository](https://github.com/pratik-takale/AI-E-Commerce-Operations-Agent)

The hosted application is a portfolio demonstration with fictional catalog data and Razorpay test-mode payments. Free-tier hosting may introduce cold starts. Links are previously deployed endpoints; availability and deployment of the latest local changes must be verified before release.

## Features

- Customer registration, login, product browsing, cart and checkout.
- Product recommendations, price and rating sorting, inventory lookup and conversational follow-ups.
- Specialized product, inventory, order, support and payment agents.
- Policy retrieval using PostgreSQL/pgvector and local embeddings.
- Order tracking, cancellation, support tickets, returns and refund workflows.
- Razorpay test-mode checkout and cash on delivery (COD).
- Role-based customer and administrative interfaces, catalog and inventory management, document ingestion and agent monitoring.

## Technology stack

| Layer | Technologies |
|---|---|
| Frontend | React, Vite, JavaScript, CSS |
| Backend | Python, FastAPI, SQLAlchemy, Alembic |
| AI | Groq LLM integration, rule-based intent routing, custom agent orchestration |
| Retrieval | fastembed, BAAI/bge-small-en-v1.5, pgvector (384 dimensions) |
| Data and state | PostgreSQL, Redis |
| Payments | Razorpay test mode, COD |
| Testing and delivery | pytest, GitHub Actions, Docker, Render, Vercel |

## Architecture

```mermaid
flowchart TD
    UI[React storefront and admin dashboard] --> API[FastAPI REST API]
    API --> ORCH[Agent orchestrator]
    ORCH --> P[Product agent]
    ORCH --> I[Inventory agent]
    ORCH --> O[Order agent]
    ORCH --> S[Support agent]
    ORCH --> M[Payment agent]
    ORCH --> L[LLM intent interpretation]
    ORCH --> R[Redis conversation state]
    P --> DB[(PostgreSQL)]
    I --> DB
    O --> DB
    S --> DB
    M --> DB
    S --> V[Policy retrieval / pgvector]
    V --> DB
    API --> PAY[Checkout and payment services]
    PAY --> G[Razorpay test gateway]
    PAY --> DB
```

## Local setup (Windows PowerShell)

Prerequisites: Python 3.13 (previously tested with 3.13.4), Node.js 22, Git, PostgreSQL with pgvector, and Redis. Start the database and Redis services before running the API.

```powershell
git clone https://github.com/pratik-takale/AI-E-Commerce-Operations-Agent.git
cd AI-E-Commerce-Operations-Agent
python -m venv venv
.\venv\Scripts\Activate.ps1
cd backend
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` using your own database URL, Redis URL, strong secret key and optional Groq and Razorpay test credentials. Never commit this file. Check the repository's `.env.example` for the complete configuration.

```powershell
alembic upgrade head
python -m uvicorn main:app --reload
```

API documentation: http://127.0.0.1:8000/docs

In a second terminal, from the repository root:

```powershell
cd frontend
npm ci
$env:VITE_API_URL = "http://127.0.0.1:8000"
npm run dev
```

Storefront: http://localhost:5173

Create an administrator and populate demo data using the repository's administration and seed scripts as described in [Deployment](docs/DEPLOYMENT.md). Do not seed an existing database without checking its contents.

## Example conversations

| Request | Intended behavior |
|---|---|
| Cheapest laptop | Rank matching catalog products by ascending price |
| Most expensive laptop | Rank matching catalog products by descending price |
| Best gaming laptop | Recommend products based on catalog specifications |
| Track my latest order | Retrieve the authenticated customer's order |
| What is your return policy? | Retrieve relevant policy document chunks |
| What is my payment status? | Retrieve the customer's recorded payment status |

Advanced RAM, processor, storage and subcategory filters are local enhancements pending final regression testing and deployment confirmation. Unsupported or ambiguous queries should not be treated as verified capabilities.

## Testing

```powershell
# From backend with the virtual environment active
python -m pip check
python -m pytest tests -v
alembic current
# From frontend
npm ci
npm run build
```

A previous baseline run reported 119 passing backend tests and a successful frontend build and CI run. This is historical evidence, not a claim about the latest branch. See [Testing](docs/TESTING.md) for release checks.

## Documentation

- [System architecture](docs/ARCHITECTURE.md)
- [AI agents and RAG](docs/AI_AGENTS.md)
- [API and database](docs/API_AND_DATABASE.md)
- [Deployment guide](docs/DEPLOYMENT.md)
- [Security and limitations](docs/SECURITY.md)
- [Testing and release checklist](docs/TESTING.md)

## Project status

Portfolio/demo application. Real-money payments, production-grade operational resilience and comprehensive security assurance are outside the verified scope. The latest local agent improvements must pass regression tests before merging and redeploying.

## Author

Pratik Anil Takale — AI Engineer portfolio project.
[GitHub](https://github.com/pratik-takale)
