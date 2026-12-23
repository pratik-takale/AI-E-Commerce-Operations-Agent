# Testing and release checklist

Latest local run: 288 backend tests passed, `pip check` reported no broken requirements, and the frontend build and GitHub CI passed. Re-run the commands below on the release commit and record the date and commit SHA.

## Commands

From backend with the correct virtual environment and test dependencies:

```powershell
python -m pip check
python -m pytest tests -v
alembic current
```

From frontend:

```powershell
npm ci
npm run build
```

## Release acceptance checks

- [ ] Fresh database migrations succeed with pgvector available.
- [ ] Registration, login and role restrictions work.
- [ ] Product catalog, stock, cart and checkout work.
- [ ] Cheapest and most expensive queries match independent SQL results in the same conversation.
- [ ] Specification filters reject nonmatching products, including combined constraints and missing specifications.
- [ ] Follow-up memory does not override explicit new searches.
- [ ] Order tracking and ticket/payment status reject cross-customer access.
- [ ] Policy retrieval returns relevant evidence or an appropriate no-match response.
- [ ] COD and Razorpay test checkout, duplicate requests and cancellation behave correctly.
- [ ] Return/refund workflow and uncertain payment recovery are checked.
- [ ] Frontend build and CI pass on the release commit.
- [ ] Live storefront and API are verified after deployment.

Record actual test count, commit SHA, date and deployment URLs when completing the release. Do not mark unchecked items as passed.
