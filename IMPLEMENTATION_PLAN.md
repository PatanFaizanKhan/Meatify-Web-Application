# Implementation Plan

Follow the execution sequence in the supplied Phase 2 prompt. Each phase has a gate; do not mark work complete until its acceptance checks pass.

1. **Inspect and report** — map existing frontend/backend/database/API/auth, identify gaps and publish the baseline report. Gate: current state and safe sequence documented.
2. **Database engineering** — add versioned, reversible Alembic migrations; prove fresh install and upgrade without losing existing catalog/customer/order data. Gate: SQLite migration/rollback tests pass and PostgreSQL migration test is available.
3. **Delivery serviceability backend** — expand database-backed Bengaluru PIN areas and enforce serviceability, delivery charge, minimum, free threshold and order snapshots. Gate: positive/negative and order-revalidation tests pass.
4. **Admin delivery-area management** — provide protected search/filter/create/update/activate/deactivate workflows. Gate: role and persistence tests pass.
5. **Customer/cart integration** — make PIN selection and delivery pricing visible and recalculate at checkout using server values. Gate: manipulation and below-minimum tests pass.
6. **Online payment integration** — implement provider lifecycle, signature verification, idempotent webhooks, failure recovery and refunds without breaking COD. Gate: provider test-mode and replay tests pass.
7. **Admin dashboard** — complete order, product, inventory, customer, offer and reporting views on existing protected APIs. Gate: admin workflows and permissions pass.
8. **Delivery portal** — support assigned jobs, validated delivery status transitions and delivery history. Gate: partners cannot access unassigned orders.
9. **Customer order tracking** — expose order history, details, timeline, delivery estimate and permitted cancellation. Gate: changes from admin/delivery are reflected.
10. **Security engineering** — verify authentication, role boundaries, validation, rate limiting, upload safety, payment handling and sensitive data controls. Gate: no unresolved critical/high findings.
11. **QA and end-to-end testing** — run mandatory PIN, COD, payment and customer-to-delivery journeys. Gate: all required regressions pass.
12. **Production readiness** — configure production DB/secrets/logging/monitoring/backups/performance and deployment. Gate: restore drill and production smoke checks verified.

## Current slice

The architecture review, SQLite migration phase, serviceability/checkout backend integration, protected delivery-area management and customer delivery-quote integration are verified. The catalog and customer storefront are implemented; the backend also has customer authentication, addresses, persistent carts, COD checkout, inventory checks, payment endpoints, and admin/delivery APIs.

- The API starts with SQLite locally and accepts a PostgreSQL connection URL.
- Product/category responses and serviceability are backed by SQLAlchemy records.
- Catalog filtering, storefront loading/error states, and persistent guest/authenticated browser carts are implemented. Guest baskets merge with the account basket at sign-in and are preserved locally if syncing fails.
- Cart quotes recalculate with the basket subtotal and selected PIN; checkout previews the selected address quote and blocks unavailable PINs or orders below the service-area minimum.
- Checkout syncs the authenticated basket and recalculates totals, delivery charges and available stock on the server.
- Payment verification now checks provider capture details; signed webhooks are replay-safe and recorded. Customer-facing Razorpay checkout, refunds and provider test-mode verification remain incomplete.
- The storefront currently places cash-on-delivery orders; the online payment UI and provider lifecycle are not verified.
- Customer order history, status timeline, delivery estimate and COD cancellation are now available at `/account`.
- Initial protected operations and delivery portals are available at `/admin` and `/delivery`; coupon/offer management, reporting and delivery history are still incomplete.

## Current delivery gate

The current gate is completing online payment integration: customer-facing Razorpay checkout, refunds, and provider-backed lifecycle/replay tests while preserving COD. Public PIN quotes and checkout snapshots use server-owned delivery settings. A PostgreSQL migration pass remains a release requirement.

## Dependencies and sequence

The data model and API contracts precede integration. Authentication and customer ownership precede persistent account carts. Inventory transactions precede order payment capture. Payment verification precedes order confirmation. Admin controls must use the same validated services as customer APIs.
