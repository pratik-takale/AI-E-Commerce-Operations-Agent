# Testing and release checklist — TechNest AI

## Verified CI baseline

The [GitHub Actions run](https://github.com/pratik-takale/AI-E-Commerce-Operations-Agent/actions/runs/51567385909) on commit `ab0b3fe` (24 December 2026) passed all three jobs.

| Check | Verified result |
| --- | --- |
| Legacy engine | 345 passed in 4.81 s |
| LangGraph engine | 345 passed in 7.61 s |
| Backend statement coverage | 40% per engine (rounded) |
| Ruff critical lint checks | Passed |
| Dependency validation and syntax checks | Passed |
| PostgreSQL/pgvector migrations | Passed |
| LangGraph checkpoint setup | Passed |
| Frontend production build | Passed |
| Test and coverage artifacts | Uploaded |

Both engines run against separate PostgreSQL/pgvector and Redis CI service containers. The test count is per engine, not 690 unique test cases. A passing suite and 40% coverage do not prove complete correctness; additional tests are needed for uncovered critical workflows. Re-run the suite on the release commit and record the actual results.

The Docker backend also started locally with successful migrations, checkpoint initialization and `ORCHESTRATOR_ENGINE=langgraph`. The latest live deployment and the new checkpoint cleanup utility's actual deletion behavior remain separate verification tasks.

## Commands

Use an isolated local or CI test database and Redis instance. Never point integration tests, seeded data or checkpoint maintenance tests at a production database.

From the repository root, activate the correct virtual environment, then:

```powershell
cd backend
python -m pip install -r requirements-dev.txt
python -m pip check
python -m ruff check app tests evaluation scripts main.py
python -m alembic upgrade head
python -m scripts.setup_graph_checkpoints
python -m alembic current
```

Run both orchestration engines:

```powershell
$env:ORCHESTRATOR_ENGINE = "legacy"
python -m pytest tests -q

$env:ORCHESTRATOR_ENGINE = "langgraph"
python -m pytest tests -q
```

Generate separate coverage reports:

```powershell
$env:ORCHESTRATOR_ENGINE = "legacy"
python -m pytest tests --cov=app --cov=evaluation --cov=main --cov-report=term-missing --cov-report=html:htmlcov-legacy --cov-report=xml:coverage-legacy.xml -q

$env:ORCHESTRATOR_ENGINE = "langgraph"
python -m pytest tests --cov=app --cov=evaluation --cov=main --cov-report=term-missing --cov-report=html:htmlcov-langgraph --cov-report=xml:coverage-langgraph.xml -q
```

From the repository root in another terminal:

```powershell
cd frontend
npm ci
npm run build
```

Coverage outputs are generated artifacts, not repository source files. Establish a realistic coverage gate only after recording the current baseline and prioritize critical payment, authentication and approval paths over a percentage alone.

## Focused regression tests

From `backend`:

```powershell
python -m pytest tests/test_graph_orchestrator.py tests/test_approval_graph.py tests/test_pending_action_service.py -v
python -m pytest tests/test_payment_recovery_service.py tests/test_rate_limit_service.py tests/test_proxy_security.py tests/test_request_context.py -v
python -m pytest tests/test_rag_metrics.py -v
python -m pytest tests/test_checkpoint_cleanup.py -v
```

The last command applies once the new cleanup tests are present in the release branch. Verify candidate eligibility, active approval protection, fail-closed Redis error handling and actual thread deletion against isolated services before enabling the apply path. Mocked Redis protection tests alone do not establish concurrency safety.

## RAG evaluation

After loading the approved demo policy files with the active embedding model:

```powershell
python -m evaluation.evaluate_rag --top-k 2
python -m evaluation.evaluate_rag --top-k 4
python -m evaluation.evaluate_rag --top-k 6
```

| Metric | Verified K=4 result |
| --- | ---: |
| Questions | 20 |
| Recall | 97.50% |
| Precision | 60.00% |
| Hit rate | 100.00% |
| MRR | 1.0000 |
| Average warm retrieval latency | 16.64 ms |

See [RAG evaluation](RAG_EVALUATION.md) for configuration, comparison and limitations. Filename-based relevance does not establish answer accuracy or hallucination rates; held-out and unanswerable questions should be added before claiming broader quality.

## Release acceptance checks

The following checklist applies to the **new release candidate**, not the earlier verified CI milestone. Check an item only when its release evidence is available.

### Backend and AI behavior

- [ ] Fresh database migrations succeed with pgvector available; checkpoint setup succeeds.
- [ ] Registration, login and role restrictions work.
- [ ] Product catalog, stock, cart and checkout work.
- [ ] Cheapest and most expensive queries match independent SQL results in the same conversation.
- [ ] Specification filters reject nonmatching products, including combined constraints and missing specifications.
- [ ] Follow-up memory does not override explicit new searches.
- [ ] Order tracking and ticket/payment status reject cross-customer access.
- [ ] Both orchestrators return compatible structured responses, including greeting, unknown and blocked requests.
- [ ] Create-order and cancellation confirmations, declines, stale action IDs, expired actions and duplicate confirmations behave safely.
- [ ] Missing approval checkpoints do not authorize execution.
- [ ] Policy retrieval returns relevant evidence or an appropriate no-match response.
- [ ] COD and Razorpay **test-mode** checkout, duplicate requests and cancellation behave correctly.
- [ ] Return/refund workflow and uncertain payment recovery are checked.
- [ ] Recovery is bounded and does not blindly retry gateway creation or affect protected payments.
- [ ] Request IDs, safe error handling, rate limits and trusted-proxy behavior are checked.
- [ ] Cleanup preview is verified; deletion remains disabled until isolated integration and concurrency checks pass.

### CI and deployment

- [ ] Both backend CI jobs pass with the final test count recorded.
- [ ] Ruff and dependency checks pass; frontend production build passes.
- [ ] CI coverage and test artifacts are available.
- [ ] Fresh local Docker build succeeds; service reports the intended engine.
- [ ] API, database and Redis health checks return HTTP 200.
- [ ] Deployment branch, commit, environment variables and secrets are reviewed.
- [ ] Live storefront and API are verified after deployment.
- [ ] A non-destructive rollback and database backup plan exists.

## Release record

| Field | Final release evidence |
| --- | --- |
| Release commit SHA | Pending |
| Release tag | Pending |
| Legacy passing tests | Pending |
| LangGraph passing tests | Pending |
| Coverage | Pending |
| GitHub Actions run | Pending |
| Render deployment commit / engine | Pending |
| Vercel deployment commit | Pending |
| Live smoke test date | Pending |
| Known exceptions or deferred operations | Record before release |

Record actual counts, commit SHA, date and deployment URLs before publishing. Do not mark unchecked items as passed or describe the portfolio demonstration as production-ready.
