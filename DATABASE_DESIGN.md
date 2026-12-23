# Database Design

## Implemented schema

- Catalog: `categories` (including image URL/alt text), `subcategories` (category-scoped image and display metadata), `products` (category, nullable subcategory FK, variation group, per-SKU package/weight, price, image URL and enabled state), and `product_images`.
- Delivery: `serviceable_pincodes` (unique PIN, area, active flag, delivery fee and minimum order).
- Identity: `users` (customer/staff role), `addresses`.
- Cart and stock: `cart_items`, `inventory`, `inventory_transactions`.
- Orders: `orders`, `order_items`, `order_status_history`.
- Payments and delivery: `payments`, `deliveries`.

Financial values use integer paise to avoid floating-point rounding. Foreign keys are enforced in PostgreSQL and explicitly enabled for SQLite connections. Starter rows are added only by `python -m app.seed`.

Alembic revision `0001_catalog_baseline` represents the original catalog database. Revision `0002_existing_commerce_schema` represents the earlier full commerce schema. Revision `0003_serviceability_and_platform_entities` adds delivery-area metadata, historical order snapshots, product images, payment transactions and coupon tables. Revision `0006_catalog_variations` adds indexed subcategory and variation-group values without rewriting product/order IDs. Revision `0007_category_subcategory_media` adds category image metadata, normalized subcategories and a nullable product-to-subcategory foreign key, backfilled from existing product subcategory labels. Fresh installations run `python -m alembic upgrade head`. A legacy catalog-only database can be stamped at `0001_catalog_baseline`; an unversioned earlier full database must be backed up, verified and stamped at `0002_existing_commerce_schema` before upgrading. Run `python -m alembic check` after reaching head.

Category and subcategory records store media URLs and alt text; uploaded files are stored under the configured local `MEDIA_DIR` and served under `/media`. Replace local storage with object storage/CDN before horizontal scaling.

Each package/weight is stored as its own product SKU, matching the existing cart, order snapshot and inventory foreign keys. A shared `variation_group` lets the storefront present compatible SKUs as choices while retaining per-SKU price, image, active status and stock. Seeded new SKUs start inactive with zero price and stock; administrators must configure them before sale.

## Remaining gaps against platform requirements

- The public quote API exposes new delivery fields; admin search/update/filter workflows for them are still incomplete.
- Checkout now populates address, area and estimate snapshots for new orders.
- `payments` and `payment_transactions` provide a ledger schema, but provider events/refunds are not yet written to it.
- Coupon schemas exist, but coupon validation, atomic redemption and admin workflows are not implemented.
- Audit, delivery-slot and delivery-area assignment entities are still not implemented.
- `users.role` represents customer/admin/staff/delivery roles; separate role/permission tables are not currently present.

## Required invariants for future phases

- Hash credentials; never persist plaintext passwords.
- Preserve order-time product names, variants and prices as immutable snapshots.
- Never delete completed financial records.
- Use database transactions and row-level locking/atomic updates for inventory reservation; enforce non-negative stock.
- Persist timestamps in UTC and use decimal-safe or integer minor units for money.
- Add reversible migrations and indexes alongside schema changes; do not silently create or drop production schema on application start.
