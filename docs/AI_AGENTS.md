# AI agents and retrieval

| Agent | Responsibility |
|---|---|
| Product | Product details, recommendations, comparison and semantic search |
| Inventory | Availability and stock checks |
| Order | Order tracking, order creation with confirmation and cancellation routing |
| Support | FAQs, complaints, returns and ticket status |
| Payment | Read-only payment, refund and return status queries |

## Intent and orchestration

Deterministic intent rules handle common requests; an LLM interpretation path assists with less structured language. The orchestrator resolves entities, applies permission checks, dispatches agent steps and combines results. Redis context supports references to previous products and orders. Explicit global rankings should search the catalog rather than rank a single remembered product.

## RAG

Policy documents are parsed, cleaned and split into chunks. The local BAAI/bge-small-en-v1.5 embedding model produces 384-dimensional vectors stored in PostgreSQL with pgvector. Similarity retrieval selects relevant chunks for grounded answers. Document ingestion, retrieval quality, source attribution and no-match behavior should be tested independently. Catalog semantic search and policy retrieval are distinct tasks.

## Recommendations

Category, brand, price, stock and rating filters constrain catalog results. Database sorting supports lowest/highest price and rating. Use-case recommendations evaluate catalog specifications. Local enhancements add typo normalization and strict RAM, storage, processor and subcategory matching; their final integration is not yet verified. Combined filters must be applied before result limits. Do not advertise complete natural-language coverage or all multilingual queries as supported.

## Interview explanation

Explain why rules and database queries are used for exact facts and transactions, while LLMs help interpret language. Discuss how retrieval reduces unsupported policy answers, how memory enables follow-ups, and how permission checks prevent cross-customer access.
