# Architecture

## Current topology

```text
Browser (React + TypeScript)
  ├─ storefront UI, browser cart and checkout
  └─ Axios /api/v1 ──> FastAPI routers ──> SQLAlchemy ──> SQLite (local) / PostgreSQL (deployment)
```

The API owns catalog, identity, cart, order, inventory and serviceability data. The frontend is a client, not an authority for price, inventory, delivery fees or serviceability.

## Module boundaries

- `frontend/src`: presentation, API client, typed API contracts and browser-only cart state.
- `backend/app/api`: HTTP routes and request/response validation.
- `backend/app/models.py`: persistence entities.
- `backend/app`: settings, database session lifecycle and application composition.
- `backend/app/seed.py`: explicit local bootstrap data; never runs implicitly at API startup.
- `backend/alembic`: versioned schema history and migration environment.

## Team responsibilities

These are logical delivery teams; individual leads have not been assigned.

- Solution Architecture coordinates API contracts, sequencing and cross-team decisions.
- Backend Development owns API behavior, business rules and integration.
- Database Engineering owns models, migrations, constraints and query performance.
- Frontend Development owns customer-facing experiences and shared client integration.
- Payment Integration owns provider setup, verification, webhooks and refunds.
- Admin Dashboard owns protected catalog, order, customer and reporting workflows.
- Delivery Management owns assignment, delivery-partner workflows and status transitions.
- QA and Automation owns focused regressions and full customer-to-delivery scenarios.
- Security and Performance owns threat controls, authorization tests and load/query review.
- DevOps and Deployment owns production configuration, monitoring, backups and release checks.

## API conventions

- Version prefix: `/api/v1`.
- JSON responses; request validation uses Pydantic.
- Collection routes accept bounded query parameters.
- Serviceability returns a positive/negative result from stored PIN-code configuration.
- Errors use FastAPI's standard structured HTTP error responses.
- All timestamps are timezone-aware UTC when timestamps are introduced.

## Security and production decisions

- Configuration comes from environment variables. No payment or cloud-storage secrets are included.
- CORS is restricted by `CORS_ORIGINS`; configure exact deployed origins.
- Bearer authentication and role checks protect customer and operations endpoints; further security validation remains outstanding.
- Razorpay endpoints exist but provider lifecycle and webhook idempotency are not production-verified.
- Production must use PostgreSQL, TLS, managed secrets, migration-based schema changes, monitoring and tested backups.

## Decisions

1. A single-brand catalog is modeled; no seller abstraction is introduced.
2. SQLite keeps local onboarding simple; PostgreSQL is the deployment target.
3. Seed records are explicit database bootstrap data, not a frontend mock API.
4. Razorpay will only be enabled when real credentials, signature verification and webhook tests are configured; no fake payment success path is provided.
