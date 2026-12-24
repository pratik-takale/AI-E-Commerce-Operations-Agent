# Deployment guide — TechNest AI

Previously deployed endpoints:

- Frontend: https://technest-ai-taupe.vercel.app
- Backend: https://technest-backend-8jnn.onrender.com
- API documentation: https://technest-backend-8jnn.onrender.com/docs

These are existing project URLs. Confirm the deployed commit and actual availability before announcing the newest release.

## Branch and release strategy

Keep changes on the improvement branch until GitHub Actions passes both backend engines and the frontend build. A push to an improvement branch does not change a Render/Vercel deployment configured for `main`. Review the provider's real deployment branch and auto-deploy settings before merging.

The verified CI baseline is commit `ab0b3fe`: 345 tests per engine, Ruff, migrations, checkpoint setup, 40% backend statement coverage and frontend build. New changes must pass again. The latest local Docker startup with the LangGraph engine was verified, but the newest live deployment remains to be checked.

## Local Docker Compose

From the repository root, ensure Docker Desktop is running. Configure the local `backend/.env` with your existing secure secret and any required local credentials. The Compose backend is configured to use the local Compose PostgreSQL and Redis services, not a deployed database. If you already use a root `.env`, use that file instead of creating a conflicting secret.

```powershell
Set-Location (git rev-parse --show-toplevel)
Test-Path backend/.env
$env:ORCHESTRATOR_ENGINE = "langgraph"
docker compose --env-file backend/.env up -d --build backend
docker compose --env-file backend/.env ps
docker compose --env-file backend/.env logs --tail 80 backend
```

The updated Dockerfile starts the API with the following startup sequence:

```dockerfile
CMD ["sh", "-c", "alembic upgrade head && python -m scripts.setup_graph_checkpoints && exec python -m scripts.run_server"]
```

This runs migrations and initializes persistent checkpoints before starting Uvicorn as a non-root user. The runtime uses the platform's `PORT` or defaults to 8000. Keep `.dockerignore` in the backend build context so local environment files, uploaded data and development artifacts are not copied into the image.

Verify the actual running engine and health endpoints:

```powershell
docker compose --env-file backend/.env exec backend python -c "from app.config import settings; print(settings.ORCHESTRATOR_ENGINE)"
curl.exe -i http://localhost:8000/health
curl.exe -i http://localhost:8000/health/db
curl.exe -i http://localhost:8000/health/redis
```

If Compose reports a missing secret, check the current working directory and the supplied environment file. Do not print the secret or regenerate it unnecessarily. Inspect an already running container with `docker exec` and the container name reported by `docker ps` when an interpolation issue prevents Compose inspection. Do not run `docker compose down -v` against data you need to preserve.

## Backend — Render

Review the existing service settings before changing them. Use the same deployment environment as the existing service unless a migration is intentionally planned.

| Setting | Recommended release configuration |
| --- | --- |
| Repository | AI-E-Commerce-Operations-Agent |
| Deploy branch | `main` after reviewed merge |
| Root directory | `backend` |
| Runtime | Existing Docker or Python configuration |
| Python | 3.13 |
| Health check path | `/health`; also verify database and Redis endpoints manually |

### Docker-based service

- Use `backend/Dockerfile` when the configured root directory is the repository root, or the Dockerfile inside the configured `backend` root.
- Let the image's startup command initialize the database/checkpoints and launch the application. Remove or update any outdated custom start override after checking its purpose.
- Confirm the database role has permission to run both Alembic migrations and LangGraph checkpoint setup. On a managed database, run approved setup separately with appropriately authorized credentials if runtime permissions are intentionally restricted.
- Preserve the current service environment settings and persistent data.

### Native Python service

- Root directory: `backend`
- Build command: `python -m pip install -r requirements.txt`
- Start command:

```bash
python -m alembic upgrade head && python -m scripts.setup_graph_checkpoints && exec python -m scripts.run_server
```

The startup entry point reads Render's assigned port and applies the explicit trusted-proxy configuration. Do not use an obsolete command that omits graph checkpoint initialization.

### Environment configuration

Use the provider's secret settings. Example names only; never commit real values:

| Variable | Guidance |
| --- | --- |
| `ENVIRONMENT` | `production` for the hosted service |
| `DATABASE_URL` | Intended PostgreSQL database with pgvector support |
| `REDIS_URL` | Intended Redis instance; needed for sessions, rate limits and pending approvals |
| `SECRET_KEY` | Retain a strong existing secret; at least 32 characters |
| `CORS_ORIGINS` | Exact HTTPS frontend origin(s), no wildcard |
| `ORCHESTRATOR_ENGINE` | Start with `legacy` for a controlled release or enable `langgraph` after checkpoint setup and smoke testing |
| `FORWARDED_ALLOW_IPS` | Only independently verified trusted ingress proxy addresses/CIDRs; leave unset until verified |
| `GROQ_API_KEY` | Optional LLM feature credential |
| `RAG_TOP_K` / `RAG_MIN_SIMILARITY` | Evaluated baseline: 4 / 0.5 |
| `RAZORPAY_ENABLED` | `false` until test checkout is explicitly configured |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` | Razorpay **test-mode** credentials only if enabled; webhook secret required |

Do not use wildcard forwarded-proxy trust or assume raw `X-Forwarded-For` is a verified client identity. While the allowlist is unset, client-IP rate limiting behind a reverse proxy can group requests under the proxy address. Verify actual ingress trust and header handling before treating deployed per-client IP limiting as complete. Keep user-scoped rate limiting and role checks active.

## Frontend — Vercel

- Root directory: `frontend`
- Framework: Vite
- Build command: `npm run build`
- Output directory: `dist`
- Set `VITE_API_URL` to the actual backend origin, without a duplicated variable name.
- Verify that the production frontend origin matches the backend CORS configuration.
- Check direct navigation to client-side routes and verify the deployed commit.

## Initial database setup and data preservation

Run migrations and checkpoint setup against the intended environment:

```bash
python -m alembic upgrade head
python -m scripts.setup_graph_checkpoints
```

Locate and review `create_admin.py`, `seed_catalog.py`, `index_products.py` and `ingest_docs.py` in the repository before executing them. Use their actual paths and options; script locations are not independently verified here. Create an admin securely, seed fictional data only when needed, index products and ingest approved policy documents. Do not reseed an existing persistent database blindly. Never expose credentials in screenshots, commits or documentation.

## Operational maintenance

### Payment recovery

The administrator-protected endpoint `POST /api/v1/payments/recover-stale-gateway` and bounded CLI can mark eligible stale gateway creation records as `unknown` for reconciliation. They do not blindly retry gateway creation or mark uncertain payments as successful.

After confirming the target environment and obtaining operational approval:

```bash
python -m scripts.recover_stale_gateway --apply --limit 100
```

For an optional Render cron job, configure the intended repository and release branch, root `backend`, a schedule such as `*/15 * * * *`, and the command above. For Docker use a custom Docker command that exits after the recovery job; otherwise the API startup command may run instead. Configure the required environment credentials securely, start with a bounded batch and monitor logs. Render cron services incur charges; verify current pricing and obtain approval before provisioning. An automatic schedule is not enabled in the verified baseline. The admin endpoint is the manual alternative.

### Expired approval checkpoints

The checkpoint maintenance utility is intended for a bounded, read-only preview:

```bash
python -m scripts.cleanup_approval_checkpoints --limit 100
```

The utility considers approval-only thread IDs with a conservative retention interval and checks Redis for active pending approvals. Do not enable `--apply` or schedule automatic deletion until candidate selection, actual deletion, error handling and concurrent confirmation are verified against an isolated database and Redis instance. Do not delete LangGraph checkpoint tables manually.

## Final release sequence

1. Run both engine test suites, Ruff, dependency checks and frontend build; review [testing checklist](TESTING.md).
2. Back up persistent data, verify migration permissions, and review secret and environment configuration.
3. Push the improvement branch and verify all CI jobs on the release commit.
4. Open a pull request into `main`. Confirm whether merge will automatically trigger Render/Vercel deployment. Merge only when ready.
5. Confirm Render startup logs show migrations and checkpoint setup, with no startup errors.
6. Confirm Vercel deployment and frontend environment settings.
7. Run the live smoke tests below and record the deployed commit SHAs.
8. Create a release tag only after acceptance checks; document deferred operational tasks.

## Live smoke test

Use demo accounts and test-mode payments only. Check:

```powershell
curl.exe -i https://technest-backend-8jnn.onrender.com/health
curl.exe -i https://technest-backend-8jnn.onrender.com/health/db
curl.exe -i https://technest-backend-8jnn.onrender.com/health/redis
```

Check the actual live deployment URLs if they changed. Then verify registration/login, catalog and inventory, chat, policy source references, order confirmation/decline, cancellation, COD and Razorpay test checkout (when enabled), customer ownership, and administrator authorization. Inspect `X-Request-ID` and structured request logs; do not publish customer or payment identifiers.

## Rollback and remaining operational limitations

- If the LangGraph path has a confirmed issue, switch the service feature flag back to `legacy` and redeploy after reviewing any in-progress approvals.
- Roll back the application to the previously verified deployment when necessary. A code rollback is not automatically a safe database schema rollback; review migrations and backups separately.
- Check free-tier PostgreSQL expiry, Redis eviction, cold-start behavior and resource limits. Model warm-up can delay the first RAG query.
- Verify host-specific trusted proxy settings, alerting, scheduled payment recovery, checkpoint lifecycle, backups, load testing and recovery procedures before claiming production readiness.
- Never use demo policy content or Razorpay test credentials to represent real commercial payment or return guarantees.
