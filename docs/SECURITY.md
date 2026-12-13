# Security and known limitations

The project is a portfolio demonstration, not a certified production commerce system.

Implemented design includes password hashing, JWT authentication, customer/admin authorization, input validation, rate limiting, server-side pricing, stock locking, payment idempotency and gateway signature checks. Verify each control on the release branch.

## Operational precautions

- Never commit `.env`, API keys, database credentials or webhook secrets. Rotate any credentials previously exposed.
- Use only Razorpay test-mode credentials and fictional customer/catalog data.
- Verify customer ownership for orders, payments and support tickets; never rely on UI visibility alone.
- Treat user input and retrieved documents as untrusted. Prompt rules alone are not a security boundary.
- Confirm webhook configuration, signature verification and reconciliation for uncertain gateway outcomes.

## Known gaps requiring further work before real production use

JWT browser storage and revocation, password recovery and stronger account verification, dependency/security audits, durable payment recovery, refund reconciliation, backup/restore, monitoring and load testing. Legacy orders without payment rows and chat checkout consistency need review. Local upload persistence and free-tier service availability also require operational planning.
