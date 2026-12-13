# Deployment guide

Previously deployed endpoints: frontend https://technest-ai-taupe.vercel.app and backend https://technest-backend-8jnn.onrender.com. Confirm current availability and branch/commit before publishing.

## Backend — Render

- Root directory: `backend`
- Build command: `pip install -r requirements.txt`
- Start command: `alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port $PORT`
- Python: previously deployed using 3.13.4.
- Provision PostgreSQL with pgvector support and Redis.
- Set `ENVIRONMENT=production`, `DATABASE_URL`, `REDIS_URL`, `SECRET_KEY`, `CORS_ORIGINS` and applicable LLM/payment variables using the provider's secret settings.
- Set CORS to the exact HTTPS frontend origin. Use Razorpay test credentials only.

## Frontend — Vercel

Root directory `frontend`, Vite framework, build `npm run build`, output `dist`. Set `VITE_API_URL` to the actual backend origin without a duplicated variable name. Verify direct navigation to client-side routes after deployment.

## Initialization

From the backend directory with the intended database configured, run migrations first. Locate and review `create_admin.py`, `seed_catalog.py`, `index_products.py` and `ingest_docs.py` in the repository before executing them. Use the actual script paths; their current locations are not independently verified here. Create an admin securely, seed fictional data only when appropriate, index products and ingest approved policy documents. Never expose credentials in screenshots, commits or documentation.

## Release

Run tests and frontend build locally, review changes and secrets, push the feature branch, verify CI, merge into main, and redeploy both services. Verify live registration, catalog, chat, checkout, admin authorization and policy retrieval. Check free-tier database expiry, Redis eviction and cold-start behavior. Maintain a backup and rollback plan before migrations on persistent data.
