# Testing Report

## Current scope

Focused tests cover catalog search/category filtering, configured and unknown PIN lookup, delivery fee thresholds, protected service-area management, email/password registration and login, delivery-contact address handling, ownership checks, COD checkout validation, storefront quote recalculation, customer order timelines, portal role/workflow behavior, payment capture verification, signed webhook replay/failure recovery, and database migration/rollback paths.

## Results

- Backend: `python -m pytest backend\tests -q` — **27 passed**.
- Frontend: `npm.cmd --prefix frontend test` — **14 passed**; `npm.cmd --prefix frontend run build` — **passed** with Vite 6.4.6.
- Migrations: five Alembic revisions; the latest removes unused phone-OTP schema while preserving customer records. Fresh SQLite upgrade, legacy data preservation, rollback and schema checks are covered.
- Seed smoke test: fresh migration followed by two seed runs; 4 categories, 7 products and 6 service areas were present without duplication.
- Backend test warning: Starlette's current `TestClient`/httpx combination is deprecated.

## Release blockers

PostgreSQL migration/integration tests, inventory concurrency and recovery tests, provider test-mode validation, customer-facing Razorpay checkout/refunds, complete product/offer/reporting administration, delivery history/slot management, accessibility, performance and broader security testing remain outstanding. Initial order-history, admin-operations and delivery-partner interfaces are implemented but need expanded end-to-end coverage.
