# Bug Tracker

Last triaged: 2026-12-22.

| ID | Severity | Description | Status / evidence |
|---|---|---|---|
| PAY-01 | High | Payment verification trusted the browser signature without checking provider capture state, order association or amount. | **Resolved.** Verify now fetches the provider payment record and confirms captured status, provider order ID, amount and INR currency. Tests cover authorized, mismatched and captured payments. |
| PAY-02 | High | Signed webhook events could be replayed and were not recorded in payment transaction history. | **Resolved.** Events are deduplicated by provider event ID (or a raw-body digest fallback) and persisted with payment status details. Replay and failed-then-captured tests pass. |
| PAY-03 | High | A pending online-payment order could be cancelled and stock restored before a late provider capture. | **Mitigated.** Customer/staff cancellation is blocked for online orders until refund handling exists; payment verification also rejects orders no longer awaiting payment. |
| ADM-01 | Low | Inventory adjustment validation used deprecated Pydantic `Field(ne=0)`. | **Resolved.** Replaced with a field validator; zero-adjustment validation is covered by a test. |
| PAY-04 | High | Customer-facing Razorpay checkout, refunds and payment reconciliation are not complete. | **Open / in progress.** Backend payment lifecycle hardening is tested; no browser payment UI, refund workflow or live provider test-mode credentials are configured. |
| TEST-01 | Low | Starlette emits a deprecation warning for the installed TestClient/httpx combination. | **Open.** Tests pass; resolve by selecting and validating a supported FastAPI/Starlette/httpx test-client combination. |

PostgreSQL integration, accessibility, operational monitoring and restore-drill checks are release gates in `IMPLEMENTATION_PLAN.md`, not verified defects.
