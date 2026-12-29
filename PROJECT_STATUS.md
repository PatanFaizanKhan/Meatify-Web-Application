# Project Status

Last updated: 2026-12-29

## Latest reliability update — implemented and locally verified

- Added customer password recovery with hashed, single-use 30-minute tokens, generic account-enumeration-safe responses, SMTP delivery, and access-token revocation after password changes.
- Added checkout idempotency so a retry using the same customer-scoped key returns the existing order. Added Alembic revision `0010_password_recovery`.
- Documented backend recovery and initial staff provisioning environment variables in `DEPLOYMENT_GUIDE.md`.
- Verification on 2026-12-29: backend suite **78 passed**, frontend suite **40 passed** (serial), and the production frontend build passed. The run emitted one existing Starlette/httpx deprecation warning.
- SMTP delivery, PostgreSQL production migration, Render deployment, and successful live Admin/Delivery sign-ins are not verified by this local run.

Status definitions follow the project brief. A module is only marked **COMPLETED** after implementation and verification.

## Phase 1 inspection report — complete

1. **Phase:** Existing-project architecture and implementation inspection.
2. **Summary:** Reviewed frontend entry points, API client, storefront/cart/checkout flow, backend router composition, SQLAlchemy entities, settings, seed behavior, tests, and current documentation. Existing React/FastAPI/SQLAlchemy architecture is retained; no rebuild or duplicate APIs are planned.
3. **Files created:** None.
4. **Files reviewed/updated for the baseline:** `README.md`, `ARCHITECTURE.md`, `DATABASE_DESIGN.md`, `IMPLEMENTATION_PLAN.md`, `API_DOCUMENTATION.md`, and this report.
5. **Existing APIs:** Catalog and serviceability; auth/profile/addresses; customer cart, checkout, orders and payment verification/webhook; admin catalog/inventory/PIN/order/customer/staff operations; delivery assignments and status updates.
6. **Database changes:** None in the inspection phase. Existing ORM tables include catalog, serviceability, users, addresses, inventory, carts, orders, payment, delivery and status history. No Alembic config or revision files exist.
7. **Baseline tests:** Prior verified state is 9 backend tests and 6 frontend tests passing with a production frontend build. These checks are rerun after implementation changes.
8. **Bugs/gaps identified:** `seed()` currently calls `Base.metadata.create_all`; migrations are absent. Serviceability lacks city/state, estimate, free-delivery threshold and timestamps. Orders do not snapshot delivery-area metadata. Payment transaction/refund history, coupons and separate product-image records are absent. Admin and delivery APIs exist, but their portals and full workflow tests do not.
9. **Resolved in this phase:** Reconciled the implementation plan and architecture/database docs to the supplied 12-phase sequence; no runtime behavior was changed.
10. **Remaining issues:** See the phase table and database gaps. Production readiness is not claimed.
11. **Security considerations:** Frontend data is not authoritative; checkout must continue to derive prices, inventory and delivery charges from the database. Existing auth/payment paths require expanded security tests.
12. **Next phase:** Database engineering, completed in Phase 2 below.

Logical teams are listed in `ARCHITECTURE.md`; team leads remain unassigned.

| Module | Assigned team | Responsible lead | Status | Dependencies | Tests / results | Remaining work |
|---|---|---|---|---|---|---|
| Architecture and repository foundation | Architecture | To be assigned | CODE COMPLETE | None | Structure and configuration reviewed | ADRs, deployment topology review |
| Database schema and migrations | Database Engineering | To be assigned | TESTING | Architecture inspection | Five Alembic migrations; latest removes unused phone-OTP schema while preserving customer data; SQLite upgrade/rollback tests cover it | PostgreSQL verification and production backup/restore exercise |
| Product and category catalog API | Backend / Product | To be assigned | TESTING | Database foundation | Catalog queries covered by the passing backend suite | PostgreSQL integration test |
| PIN-code serviceability API | Backend / Delivery | To be assigned | TESTING | Database foundation | Active/inactive/unknown PIN, quote threshold, checkout snapshots, admin CRUD/filter and role restrictions pass | PostgreSQL integration test |
| Responsive customer storefront | Frontend / Customer | To be assigned | TESTING | Catalog API | 14 frontend tests pass; production build passes; responsive location-first navigation, catalog filters, email/password account flow and `/account` order history | Product detail, online payment UI, broader accessibility |
| Browser and server-side cart | Frontend / Customer | To be assigned | TESTING | Catalog API, authentication | Browser cart, authenticated cart sync, subtotal-based delivery quote and minimum-order checkout block covered | Reconciliation UX and price-change handling |
| Authentication and authorization | Backend / Authentication | To be assigned | TESTING | User schema and security design | Name/email/password registration and email/password sign-in covered by backend and frontend tests | Account recovery, refresh/revocation and broader RBAC tests |
| Checkout, orders and inventory | Backend / Cart, Orders, Inventory | To be assigned | TESTING | Auth, cart, transactions | Checkout validates serviceability, price and stock; delivery phone is collected with the address | Reservations, failure recovery, concurrency and order lifecycle tests |
| Payments and refunds | Backend / Payments | To be assigned | IN PROGRESS | Orders, Razorpay credentials | Provider capture/amount verification and signed replay-safe webhooks covered by the 27-test backend suite | Customer-facing payment UI, refunds/reconciliation and provider test-mode integration |
| Admin dashboard and APIs | Frontend + Backend / Admin | To be assigned | IN PROGRESS | Auth and RBAC | Protected overview, orders, service areas, inventory and customer UI; API role tests pass | Product/offer workflows, reporting, audit trail and expanded RBAC |
| Delivery portal and operations | Frontend + Backend / Delivery | To be assigned | IN PROGRESS | Orders and service areas | Protected assignment portal supports validated dispatch/delivery status changes | Delivery history, slots/capacity and end-to-end partner tests |
| Production readiness | QA, Security, DevOps | To be assigned | NOT STARTED | All production modules | Not run | CI/CD, threat review, backup/restore and smoke tests |

This status report records the current implementation only; no named team leads or production credentials were supplied.

## Phase 2 database engineering report — SQLite verification complete

1. **Phase:** Versioned database schema and migration foundation.
2. **Summary:** Added three revisions for the original catalog, the existing commerce schema, and additive serviceability/order-snapshot/platform entities. Added explicit data-preserving upgrade paths for the two known unversioned schemas.
3. **Files created:** `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/script.py.mako`, `backend/alembic/README`, revisions `0001_catalog_baseline.py`, `0002_existing_commerce_schema.py`, `0003_serviceability_and_platform_entities.py`, and `backend/tests/test_migrations.py`.
4. **Files modified:** `backend/app/models.py`, `backend/app/seed.py`, `README.md`, `ARCHITECTURE.md`, `DATABASE_DESIGN.md`, `IMPLEMENTATION_PLAN.md`, and this report.
5. **APIs:** No route contract changed in this phase; API adoption is Phase 3.
6. **Database changes:** Added product images, payment transaction history, coupon/redemption schema, delivery-area city/state/fee/threshold/estimate/timestamps, and immutable order delivery snapshots. Historical order snapshots are backfilled from existing addresses and service-area records.
7. **Tests executed:** Migration tests cover fresh upgrade/rollback, catalog row preservation through upgrade/rollback, database constraints, schema comparison, and retaining customer/order rows while upgrading an unversioned legacy commerce schema. Backend: 12 passed. Frontend: 6 passed. Production build: passed.
8. **Issues found/resolved:** `seed()` previously called `create_all`, bypassing revision tracking; it now requires migrations first. Missing constraints and historical delivery snapshots are included in the new schema/migration.
9. **Remaining issues:** PostgreSQL was unavailable for this run. New APIs do not yet populate snapshots on newly placed orders or expose the full serviceability fields. Downgrading past the commerce revision drops later commerce/platform tables and must only be done with a verified backup.
10. **Security considerations:** PIN uniqueness and non-negative pricing constraints are database-enforced. Stamping an existing schema is intentionally an operator action and must follow a backup and schema verification.
11. **Next phase:** Serviceability and checkout API integration, completed in Phase 3 below.

## Phase 3 serviceability backend report — implementation complete, SQLite verified

1. **Phase:** Bengaluru PIN-code serviceability and checkout enforcement.
2. **Summary:** Public PIN lookup now exposes city/state, minimum order, fee, free-delivery threshold and estimate. The fee quote uses the submitted subtotal only for display; checkout independently calculates its own subtotal, fee and total. New orders snapshot the delivery address, locality and estimate.
3. **Files created:** `backend/app/serviceability.py`.
4. **Files modified:** `backend/app/schemas.py`, `backend/app/api/routes.py`, `backend/app/api/commerce.py`, `backend/tests/conftest.py`, `backend/tests/test_serviceability.py`, `backend/tests/test_commerce.py`, `API_DOCUMENTATION.md`, `DATABASE_DESIGN.md`, `IMPLEMENTATION_PLAN.md`, and this report.
5. **APIs changed:** `GET /api/v1/serviceability/{pincode}` accepts optional `subtotal_paise` and returns the expanded quote; `POST /api/v1/checkout` calculates server-side delivery charges and returns order-time address/service-area snapshots.
6. **Database changes:** No new migration; uses the Phase 2 schema.
7. **Tests executed:** Serviceability and commerce suites pass, covering inactive/unknown PINs, free-delivery threshold, minimum order, backend revalidation and order snapshots. Full backend suite: 15 passed; frontend suite: 6 passed; production build passed.
8. **Issues found/resolved:** Checkout previously charged the configured fee unconditionally and did not store delivery snapshots; both paths now apply the configured threshold and preserve snapshot values.
9. **Remaining issues:** Admin APIs do not yet expose all serviceability fields or search/filter and delete workflows. Storefront/cart still needs a delivery-quote display and PIN-driven recalculation. PostgreSQL verification remains outstanding.
10. **Security considerations:** The checkout ignores client-submitted delivery fees and rechecks address ownership, active PIN serviceability, minimum order and inventory from database records.
11. **Next phase:** Protected admin delivery-area management, completed in Phase 4 below.

## Phase 4 admin delivery-area management — implementation complete, SQLite verified

1. **Phase:** Protected PIN-code/service-area management for administrators.
2. **Summary:** Admins can create and fully update delivery-area settings, filter and search areas, deactivate areas without losing configuration, and delete areas only when no order history refers to them. Admin/staff can read the paginated list; write operations require the admin role.
3. **Files created:** `backend/tests/test_admin_serviceability.py`.
4. **Files modified:** `backend/app/api/admin.py`, `backend/tests/conftest.py`, `API_DOCUMENTATION.md`, and this report.
5. **APIs changed:** `GET /api/v1/admin/pincodes` supports search, active-state filtering and pagination; `PUT /api/v1/admin/pincodes/{pincode}` upserts the full area configuration; `DELETE` rejects missing PINs and areas with order history.
6. **Database changes:** None; uses the Phase 2 service-area schema and existing order history.
7. **Tests executed:** Coverage includes admin create/update, all configured quote fields, search/filter, inactive status reflected by the public API, successful deletion without history, 409 deletion refusal with order history, and customer-role denial. Backend suite: 18 passed.
8. **Issues found/resolved:** Corrected path/dependency annotations so the routes import correctly, and added a test admin token fixture.
9. **Remaining issues:** PostgreSQL verification and the broader admin dashboard UI/workflows remain outstanding.
10. **Security considerations:** Read access is limited to admin/staff; writes and deletes are admin-only. Service areas referenced by orders cannot be deleted.
11. **Next phase:** Customer/cart delivery quote integration, completed in Phase 5 below.

## Phase 5 customer/cart delivery quotes — implementation complete, frontend verified

1. **Phase:** Show delivery pricing from the selected PIN and enforce quote eligibility before checkout.
2. **Summary:** The basket requests a quote using its current subtotal, displays serviceability, fee/free-delivery threshold, minimum order, estimated time and estimated total. Checkout quotes the actual selected/new address PIN and disables order placement for unavailable PINs or subtotals below the configured minimum. Checkout still independently recalculates all values on the server.
3. **Files created:** `frontend/src/DeliveryQuote.tsx` and `frontend/src/useDeliveryQuote.ts`.
4. **Files modified:** `frontend/src/api.ts`, `frontend/src/types.ts`, `frontend/src/App.tsx`, `frontend/src/CheckoutPanel.tsx`, frontend tests, `frontend/src/styles.css`, `README.md`, `IMPLEMENTATION_PLAN.md`, `API_DOCUMENTATION.md`, `TESTING_REPORT.md`, and this report.
5. **APIs changed:** Frontend serviceability requests now pass the current `subtotal_paise`; no backend contract change was required.
6. **Database changes:** None.
7. **Tests executed:** Frontend tests cover subtotal-based quote recalculation, successful COD checkout and blocking unavailable/below-minimum addresses. Backend suite: 18 passed; frontend suite: 9 passed; TypeScript check and production build passed.
8. **Issues found/resolved:** The cart previously deferred fee/availability display until checkout. PIN entry is now separate from the saved delivery PIN so an unsuccessful lookup does not silently change the cart's quote destination.
9. **Remaining issues:** Online payment integration, broader account/order UX, PostgreSQL verification and production release checks remain outstanding.
10. **Security considerations:** Displayed quotes are informational; checkout continues to ignore client-side pricing and revalidates the PIN, minimum, inventory, subtotal and delivery charge using server data.
11. **Next phase:** Online payment integration; Razorpay/provider lifecycle and webhook behavior require dedicated test-mode verification.

## Phase 6 online payment hardening — backend verified, integration in progress

1. **Phase:** Secure payment verification and idempotent Razorpay webhook handling.
2. **Summary:** Client-submitted signatures no longer mark orders paid by themselves. The API confirms the provider payment is captured for the correct order, amount and currency. Signed captured/failed webhooks are validated, persisted in payment transaction history and deduplicated by provider event ID, with a body-digest fallback. Failed attempts can transition to captured when the provider later reports success.
3. **Files created:** `backend/tests/test_payments.py` and `backend/tests/test_admin_inventory.py`.
4. **Files modified:** `backend/app/api/commerce.py`, `backend/app/api/admin.py`, `backend/tests/conftest.py`, `BUG_TRACKER.md`, `API_DOCUMENTATION.md`, `IMPLEMENTATION_PLAN.md`, `TESTING_REPORT.md`, and this report.
5. **APIs changed:** `POST /api/v1/payments/verify` now confirms status/details with Razorpay before updating the order; `POST /api/v1/payments/webhook` validates event structure, amount/currency and replay identifiers. Online-payment cancellations are blocked until a refund workflow can safely reconcile them.
6. **Database changes:** No migration; payment transaction history and unique provider event IDs from Phase 2 are now used.
7. **Tests executed:** Coverage includes authorization ownership, invalid signatures, non-captured and mismatched provider responses, successful verification/replay, webhook signature rejection, event replay deduplication, failed-then-captured recovery and server-side provider request authentication. Backend suite: 24 passed; frontend suite: 9 passed; production build passed.
8. **Issues found/resolved:** Fixed the verified payment-state trust gap and webhook replay/audit gap; replaced deprecated inventory zero validation. The empty local SQLite database was migrated and seeded, then `alembic check` passed.
9. **Remaining issues:** Browser payment UI, refunds/reconciliation, live Razorpay test-mode validation, PostgreSQL and full production security/operational review remain outstanding.
10. **Security considerations:** The browser cannot assert payment capture. Payment and webhook state changes are tied to the provider order and expected amount; pending online orders cannot be cancelled/restocked while payment may still complete.
11. **Next phase:** Complete the customer-facing Razorpay payment flow and refund lifecycle after provider test credentials/configuration are available.

## Phases 7–9 operations and order-tracking interfaces — initial workflows implemented

1. **Phases:** Admin operations, delivery partner portal and customer order tracking.
2. **Summary:** Added protected `/admin` and `/delivery` pages and `/account` order history. Admin users can view metrics, orders, customers, inventory and service areas, update allowed order states, adjust stock and assign a delivery partner by user ID. Delivery users see only their assigned jobs and can perform server-validated transitions. Customers can review order items/status/estimate, view an ownership-protected timeline and cancel eligible COD orders.
3. **Files created:** `frontend/src/AdminDashboard.tsx`, `frontend/src/DeliveryPortal.tsx`, `frontend/src/OrdersPage.tsx`, `frontend/src/PortalLogin.tsx`, `frontend/src/session.ts`, `frontend/src/Portals.test.tsx`, and `backend/tests/test_order_tracking.py`.
4. **Files modified:** `frontend/src/api.ts`, `frontend/src/types.ts`, `frontend/src/main.tsx`, `frontend/src/App.tsx`, `frontend/src/styles.css`, `backend/app/api/commerce.py`, `API_DOCUMENTATION.md`, `README.md`, `IMPLEMENTATION_PLAN.md`, `TESTING_REPORT.md`, and this report.
5. **APIs changed:** Added `GET /api/v1/orders/{order_id}/timeline`, scoped to the authenticated order owner. Existing admin and delivery APIs are connected to the new pages.
6. **Database changes:** None; uses existing order status history, inventory, delivery assignments and service-area records.
7. **Tests executed:** Customer order ownership/timeline, customer COD cancellation, admin overview, delivery-partner status workflow, backend permissions and full regression suites. Backend: 25 passed; frontend: 12 passed; TypeScript check and production build passed.
8. **Issues found/resolved:** Customer order timeline was stored internally but not exposed through a customer-authorized endpoint; it is now visible and reflects admin status updates.
9. **Remaining issues:** Admin product/category/coupon/reporting workflows, delivery job history and slot/capacity controls, richer order-detail tracking and production-grade authorization/accessibility checks remain.
10. **Security considerations:** Portal routes require sign-in and the APIs enforce roles and ownership. Client-side route gating is UX only; server authorization remains authoritative.
11. **Next phase:** Complete the Razorpay customer flow/refunds, then finish the remaining admin/delivery functions and run end-to-end QA.

## Catalog SKU and variation support — implemented, local checks passed

1. **Phases:** Catalog schema, API, customer selection, admin SKU controls and cart-compatible SKU integration.
2. **Summary:** Products are represented as sellable SKUs, retaining the current product IDs used by carts, order snapshots and inventory. Shared variation-group keys combine weight or egg-package SKUs into customer selections. The catalog query supports subcategory, price and in-stock filtering; the customer UI supports those filters and pagination. Admins can add/edit a SKU's category, group, package label, paise price, image URL, enabled state and display order. Stock continues to be managed through the existing inventory workflow.
3. **Files created:** `backend/alembic/versions/0006_catalog_variations.py`; `frontend/public/placeholders/chicken.svg`, `mutton.svg`, `seafood.svg` and `eggs.svg`.
4. **Files modified:** Backend catalog models, schemas, seed data, routes and admin API; frontend storefront, admin dashboard, API client, types, styles and focused tests; `README.md`, `API_DOCUMENTATION.md`, `DATABASE_DESIGN.md` and this report.
5. **APIs changed:** `GET /api/v1/products` adds subcategory, paise price and in-stock filters and returns SKU group/stock fields. Admin product list/create/update APIs expose the new SKU fields; enabling an SKU requires a configured positive price.
6. **Database changes:** Revision `0006_catalog_variations` adds indexed `subcategory` and `variation_group` product columns. It preserves current product IDs and needs no cart/order/inventory rewrite.
7. **Tests executed:** Backend regression suite: 29 passed. Frontend suite: 17 passed. TypeScript production build passed. A temporary SQLite database upgraded through all migrations, seeded 433 SKUs, verified the four brown-egg pack labels and confirmed repeat seeding is idempotent.
8. **Issues found/resolved:** Existing seeded stock-photo URLs were not verified as raw product photography; matching legacy seed URLs are cleared during seeding and category-specific placeholders are shown until accurate imagery is configured. Existing checkout and Bengaluru PIN validation remain on their prior SKU-compatible paths.
9. **Remaining issues:** New catalog SKUs are intentionally inactive with zero price/stock until configured. No approved product photographs or business prices were supplied; admins must enter these before enabling the new SKUs. The admin currently accepts primary image URLs, not direct file uploads/object-storage management; category creation and full gallery controls are also outstanding.
10. **Security considerations:** Checkout continues to determine price and inventory from database SKU IDs, not client values. Admin write permissions remain role-protected, and zero-priced SKUs cannot be activated through the admin product API.
11. **Next phase:** Provide verified raw-product/package images and approved prices, then configure/activate the catalog and run end-to-end device and production-database QA.

## Direct product image upload report — implementation complete, local checks passed

1. **Phase:** Secure product media upload and storage.
2. **Summary:** Added protected multipart upload handling for product SKUs. JPEG, PNG and WebP signatures are accepted; text files and mismatched content are rejected; uploads are capped at 10 MB. Files receive unique names and are served from a configured local media directory.
3. **Files created:** No migration or runtime media files in the source tree.
4. **Files modified:** `backend/app/config.py`, `backend/pyproject.toml`, `backend/app/main.py`, `backend/app/api/admin.py`, `frontend/src/api.ts`, `frontend/src/AdminDashboard.tsx`, `frontend/src/styles.css`, `backend/tests/test_admin_inventory.py`, API/README documentation.
5. **APIs changed:** Added `POST /api/v1/admin/products/{product_id}/images/upload`; local uploaded URLs participate in existing image create/list/update/delete flows.
6. **Database changes:** None; uploaded images use the existing `product_images` table.
7. **Tests performed:** Backend 33 passed, including valid/invalid multipart upload tests; frontend 17 passed; production frontend build passed.
8. **Issues identified:** Local media storage is suitable for a single-server deployment. CDN/object storage and deletion reconciliation should be added for horizontally scaled production deployments.
9. **Issues resolved:** Fixed a `Path` name collision, separated FastAPI route parameters from local filesystem paths, and ensured deletion removes a local `/media/products/...` file alongside its database record.

## Catalog detail and image-gallery report — implementation complete, local checks passed

1. **Phase:** Public product detail/subcategory APIs and admin SKU gallery management.
2. **Summary:** Added a product-detail endpoint with active variation siblings and gallery entries, plus a database-backed subcategory endpoint. The admin product editor now includes URL-based primary/additional image management with alt text, display order, primary selection and delete fallback.
3. **Files created:** No new runtime files in this continuation.
4. **Files modified:** `backend/app/schemas.py`, `backend/app/api/routes.py`, `backend/app/api/admin.py`, `frontend/src/AdminDashboard.tsx`, `frontend/src/api.ts`, `frontend/src/types.ts`, `frontend/src/styles.css`, focused backend/frontend tests and API/README documentation.
5. **Database changes:** No migration; this slice uses the existing `product_images` table and the `0006_catalog_variations` SKU fields.
6. **APIs implemented:** Public subcategory and product-detail routes; admin product image list/create/update/delete routes.
7. **Features completed:** Subcategory discovery, variation-aware product details, category/variation gallery reads, primary image updates, additional image ordering, safe delete fallback and category-specific missing-image placeholders.
8. **Tests performed:** Backend 31 passed; frontend 17 passed; production frontend build passed.
9. **Issues identified:** Browser file-upload/object-storage and CDN transformation remain outside URL-based gallery management. No verified raw/package photographs or approved prices were provided, so seeded SKU activation remains intentionally blocked.
10. **Issues resolved:** Removed the missing public detail/subcategory contracts and exposed image CRUD from the existing protected admin workflow. Updated product image primary/delete behavior preserves an existing gallery fallback instead of a generic unrelated image.

## Visual category and subcategory media report — implementation complete, checks passed

1. **Phase:** Visual catalog navigation, normalized subcategory media and product details.
2. **Summary:** Added category and subcategory image records with a reversible database migration and legacy product-subcategory backfill. The storefront now presents image-led category/subcategory navigation, visible placeholder notices, responsive product-detail galleries and variation selectors. Admins can edit category/subcategory records and upload images.
3. **Files created:** `backend/alembic/versions/0007_category_subcategory_media.py`.
4. **Database changes:** Revision `0007_category_subcategory_media` adds category image metadata, the `subcategories` table and a nullable indexed product foreign key. SQLite-compatible batch alteration is used for adding/dropping the product FK.
5. **APIs changed:** Public category/subcategory/product-detail responses include image metadata. Admin category/subcategory CRUD and image-upload routes use the shared validated local media storage.
6. **Tests performed:** Backend 33 passed; frontend 17 passed; TypeScript/Vite production build passed.
7. **Issues identified:** Seed imagery remains placeholder art pending approved category, subcategory, product and egg-package photography. No prices or product imagery are invented.
8. **Issues resolved:** Fixed SQLite migration failure; added responsive styles for category cards, subcategory cards, admin image previews and product details; visible labels distinguish placeholders from configured images.
