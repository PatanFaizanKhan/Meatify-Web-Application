# API Documentation

Base path: `/api/v1`. Interactive OpenAPI is available at `/docs` while the backend is running.

## `GET /health`

Returns `{"status":"ok"}`.

## `GET /api/v1/categories`

Returns active categories ordered by sort order and name, including image URL and alt text. Categories without approved imagery use clearly identified placeholders.

## `GET /api/v1/subcategories`

Returns active subcategories which have active products. Optional `category` filters by category slug. Each item includes its category ID, slug, image URL and alt text.

## `GET /api/v1/products`

Query parameters: `q` (optional search), `category` (category slug), `subcategory`, `min_price_paise`, `max_price_paise`, `in_stock`, `sort` (`featured`, `price-asc`, `price-desc`, `name`, `bestselling`, or `popular`), `limit` (1–100, default 24), and `offset` (default 0). Bestseller ranking uses units in delivered orders; popular ranking uses units in delivered orders from the last 30 days. Products without qualifying deliveries are excluded from those rankings. Returns `items` and `total`; only active products in active categories are included. Each item includes its `subcategory`, `variation_group`, active SKU `unit_label`, configured price, optional `compare_at_price_paise`, and available inventory. A compare-at price must be greater than the positive selling price and is used only for a genuine product-price discount. Active SKUs sharing a `variation_group` are selectable product/package options; the cart continues to reference the selected SKU's product ID.

## `GET /api/v1/offers`

Returns active coupons that have started, have not expired, and have remaining uses. Only customer-display fields are exposed; unavailable offers are omitted.

## `GET /api/v1/products/{slug}`

Returns an active product with category/subcategory image metadata, its ordered gallery and active product/package variations in the same variation group.

## `GET /api/v1/serviceability/{pincode}`

Accepts a six-digit PIN code. Optional `subtotal_paise` (non-negative, default `0`) calculates the delivery fee using the configured free-delivery threshold. The response includes serviceability, locality, city/state, delivery fee, minimum order, free-delivery threshold and estimated delivery time. Unknown and inactive PIN codes are not serviceable; invalid formats return HTTP 422.

## Authentication

- `POST /api/v1/auth/register` creates a customer account from a name, email, phone number and password, and returns a bearer token.
- `POST /api/v1/auth/login` authenticates customer accounts with either their registered email or phone number and password. Staff roles cannot use this endpoint.
- `POST /api/v1/auth/admin/login` authenticates only active Admin accounts using their registered phone number and password.
- `POST /api/v1/auth/delivery/login` authenticates only active Delivery accounts using their registered phone number and password.
- `POST /api/v1/auth/password/reset/request` accepts an email and returns a generic `202` response. For an active customer, Admin, or Delivery account, the backend sends a single-use reset link that expires after 30 minutes. SMTP must be configured; delivery failures are logged without disclosing whether the email belongs to an account.
- `POST /api/v1/auth/password/reset/confirm` accepts `token` and `new_password`, updates the eligible account password, consumes the token, revokes prior access tokens, and returns a new bearer token.
- `POST /api/v1/auth/password/change` changes the authenticated account password and revokes existing access tokens.
- `GET /api/v1/auth/me` returns the authenticated profile.
- `PATCH /api/v1/auth/me` updates an authenticated customer's display name; account email is not editable through this endpoint.
- `GET` and `POST /api/v1/auth/addresses` list and create the current customer's addresses; `PATCH /api/v1/auth/addresses/{address_id}` updates an owned address.
- `DELETE /api/v1/auth/addresses/{address_id}` removes an owned address if it is not referenced by an order; a referenced address returns `409` to preserve order history.

Customer accounts can use their registered phone number or email with a password. Admin and Delivery portals use separate phone/password endpoints; an Admin credential cannot authenticate through the Delivery endpoint, and a Delivery credential cannot authenticate through the Admin endpoint. Email remains the staff account recovery address.

Send authenticated requests with `Authorization: Bearer <access_token>`.

- `PATCH /api/v1/auth/addresses/{address_id}` replaces an address owned by the current account; another customer's address returns 404.

## Cart and checkout

- `GET /api/v1/cart` returns the authenticated customer's server-side cart.
- `PUT /api/v1/cart/items/{product_id}` sets a cart-line quantity; `DELETE` on the same path removes it.
- `DELETE /api/v1/cart` clears all cart lines for the authenticated customer and returns `204 No Content`.
- `POST /api/v1/checkout` validates the customer-owned delivery address, active service area, minimum order, product availability and inventory. It calculates delivery charges and the final total from database values, snapshots delivery details on the order, then clears the cart. An optional `idempotency_key` (16–64 URL-safe characters) makes same-key retries for one customer return the existing order. The storefront currently offers cash on delivery.
- `GET /api/v1/orders` and `GET /api/v1/orders/{order_id}` return the current customer's orders. `POST /api/v1/orders/{order_id}/cancel` cancels eligible unpaid orders.
- `GET /api/v1/orders/{order_id}/timeline` returns status history for an order owned by the authenticated customer; other users receive 404.
- Online-payment orders cannot be cancelled while the provider outcome is unresolved; refunds and reconciliation are not yet implemented.

`payment_method` supports `cod` and `razorpay` in the API. `POST /api/v1/payments/verify` checks the browser signature and then confirms the payment is captured for the expected provider order, amount and INR currency. The signed webhook endpoint records supported payment events and deduplicates replayed event IDs. Both routes require server-side credentials. Provider-backed test-mode verification, refunds and reconciliation remain outstanding.

## Customer engagement

The following customer endpoints require an authenticated customer bearer token:

- `GET /api/v1/wishlist` lists the customer's saved products. `PUT /api/v1/wishlist/items/{product_id}` saves a product idempotently; `DELETE` on the same path removes it.
- `POST /api/v1/reviews` accepts `order_item_id`, `rating` (1–5), and review `body`. The item must belong to the customer and its order must be delivered. A purchase line can be reviewed once; new reviews are pending until an admin approves them.
- `GET /api/v1/reviews/mine` lists the customer's reviews. `GET /api/v1/products/{product_id}/reviews` exposes approved feedback only.
- `POST /api/v1/orders/{order_id}/reorder` adds currently available products from an owned order to the customer's cart using current product records; unavailable or quantity-limited items are listed in the response.
- `GET /api/v1/products/{product_id}/recommendations` returns related in-stock products and co-purchase/popularity results from delivered orders. Empty purchase history produces no fabricated purchase-based recommendations.
- `GET /api/v1/notifications` lists the customer's in-app notifications. `PATCH /api/v1/notifications/{notification_id}/read` marks an owned notification as read.
- `GET` and `PUT /api/v1/notifications/preferences` read and update `promotional_offers_enabled`, which defaults to false. Offer notifications are queued only for opted-in customers when an eligible coupon is created.

Admins can review submissions through `GET /api/v1/admin/reviews` (optional `review_status=pending|approved|rejected`) and set moderation state with `PATCH /api/v1/admin/reviews/{review_id}`, using `{"status":"approved"}` or `{"status":"rejected"}`. Notifications are in-app only; email and WhatsApp delivery are not configured.

## Operations

Admin routes are under `/api/v1/admin`; delivery-partner routes are under `/api/v1/delivery`. Every Admin endpoint requires an active `admin` role bearer token; staff, delivery, and customer tokens are rejected. See the interactive OpenAPI specification for request and response schemas.

- `GET /api/v1/admin/products` lists active and inactive SKUs (admins only).
- `POST /api/v1/admin/staff` creates a team account. Admin and Delivery roles require a unique registered phone number and a temporary password of at least 12 characters; the password is hashed and the account must change it before using protected APIs.
- `PATCH /api/v1/admin/staff/{staff_id}` can update a staff phone number; a phone already assigned to another account returns `409` and changing the phone revokes active sessions.
- `GET /api/v1/admin/reports/sales?days=30` returns daily order counts, paid-order counts, and paid revenue in Asia/Kolkata time. `days` is optional and limited to 7–365.
- `POST /api/v1/admin/products` and `PATCH /api/v1/admin/products/{product_id}` create or update an SKU (admin-only), including category, subcategory, variation group, unit/package, selling and optional compare-at prices in paise, primary image URL, display order and enabled state. An enabled SKU requires a positive configured price; a compare-at price must be greater than the selling price.
- `DELETE /api/v1/admin/products/{product_id}` removes an SKU from the storefront by deactivating it; its product ID and order history are retained.
- `GET /api/v1/admin/categories` and `GET /api/v1/admin/subcategories` list category and subcategory records, including inactive records. Subcategories can be filtered with `category_id`.
- `GET /api/v1/admin/products/{product_id}/images` lists the SKU gallery.
- `POST /api/v1/admin/products/{product_id}/images` adds a URL-based gallery image; `set_primary=true` immediately updates the SKU primary image.
- `PATCH /api/v1/admin/products/{product_id}/images/{image_id}` replaces or reorders a gallery image.
- `DELETE /api/v1/admin/products/{product_id}/images/{image_id}` removes a gallery image and falls back to another image or an empty primary URL.
- `POST /api/v1/admin/products/{product_id}/images/upload` accepts one multipart `file` plus alt text, display order and primary-image flags. It allows JPEG, PNG and WebP only, limits uploads to 10 MB, stores files under `MEDIA_DIR/products`, and serves them at `/media/products/...`.
- `POST /api/v1/admin/categories` and `PATCH /api/v1/admin/categories/{category_id}` create or update category details and image metadata. `POST /api/v1/admin/categories/{category_id}/image/upload` uploads a JPEG, PNG or WebP image (maximum 10 MB) to local media storage.
- `POST /api/v1/admin/subcategories` and `PATCH /api/v1/admin/subcategories/{subcategory_id}` create or update subcategories and image metadata. `POST /api/v1/admin/subcategories/{subcategory_id}/image/upload` uploads an image using the same formats and size limit.

Category and subcategory upload URLs are served under `/media/categories/...` and `/media/subcategories/...`, respectively. Uploaded files are stored locally; production object storage and CDN delivery are not configured.

Delivery-area administration:

- `GET /api/v1/admin/pincodes` is available to admins only. Optional `q` searches PIN code, area and city; `is_serviceable` filters active/inactive areas; `limit` (1–100, default 50) and `offset` paginate results.
- `PUT /api/v1/admin/pincodes/{pincode}` is admin-only and creates or fully updates a delivery area, including city/state, serviceability, delivery fee, minimum order, free-delivery threshold and estimated delivery time. The path PIN must match the request body.
- `DELETE /api/v1/admin/pincodes/{pincode}` is admin-only. Areas with order history cannot be deleted; deactivate them instead.

The backend exposes these endpoints, and protected Admin and Delivery portals are available in the storefront. PostgreSQL integration, customer-facing online payments, refunds/reconciliation, and production-grade security/operational verification remain outstanding.
