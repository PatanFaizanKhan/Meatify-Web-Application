# MEATIFY — Freshness Delivered to Your Doorstep

MEATIFY is a single-brand meat ordering platform for configured Bangalore service areas. This repository is a phased full-stack implementation, not a claim that every production integration in the brief is already operational.

## Current implementation

- React, TypeScript and Vite storefront with responsive product search, category filters, price/name sorting, persistent wishlist toggles, PIN-code lookup, live delivery quotes and a persistent browser cart.
- FastAPI REST API backed by SQLAlchemy. Products, categories and serviceable PIN codes are read from the database.
- Product catalog SKUs can be grouped by cut/variety, with independent package label, price, image URL, enabled state and inventory; the customer storefront supports size/package selection, subcategory, price and in-stock filters.
- The Chicken catalog seed includes the Liver subcategory, four stocked Chicken Liver pack sizes, and the project-owner-supplied chicken cut photos used for curry cuts, liver, keema, and boneless cubes.
- Customer accounts use name, email and password for registration, then email/password for sign-in. Phone numbers are collected for delivery addresses, not account login.
- Customer and Admin password recovery are supported with single-use, expiring email links; SMTP must be configured on the backend. Password changes and staff password resets revoke existing access tokens.
- Saved delivery addresses, guest and authenticated carts, and cash-on-delivery checkout are connected to the storefront. Guest baskets persist locally and are merged into the signed-in basket before checkout. Checkout previews delivery charges and minimum-order eligibility for the selected address.
- Checkout accepts an idempotency key so retrying the same request returns the original order instead of creating a duplicate.
- Customer order history includes current status, delivery estimate, item details, timeline and eligible COD cancellation.
- Protected operations pages are available at `/admin` and `/delivery`; they provide dashboard/order/service-area/inventory/customer and assigned-delivery workflows.
- The admin product catalog supports SKU creation and editing. Inventory remains independently managed through the inventory tab.
- The admin product catalog includes URL-based primary/gallery image management. Product cards, product details and the cart use only that SKU's configured image or gallery; they never substitute a different cut's category/subcategory photo. If no SKU photo exists, a category placeholder is shown and product details explain how to add the exact cut photo.
- The admin can also upload a JPEG, PNG or WebP (maximum 10 MB) as a SKU gallery image. Uploads are validated by file signature, stored under `MEDIA_DIR/products`, served at `/media/products/...`, and can become the primary SKU image immediately.
- Category and subcategory browsing uses locally stored photos only where the image is a reasonable match; otherwise it uses a category placeholder rather than reusing a different cut. Admins can edit category/subcategory metadata and upload JPEG, PNG or WebP images. Product details show matching SKU variations and gallery images.
- The backend includes Razorpay order, verification and webhook APIs; customer-facing online checkout, refunds and live provider verification remain incomplete.
- PostgreSQL is the intended deployment database. SQLite is supported for a frictionless local start.
- Seed command adds replaceable starter catalog and service-area records to the configured database.

The application remains a phased implementation: full payment/refund lifecycle, offer/reporting administration, delivery history, PostgreSQL verification and deployment hardening are still incomplete. Local media storage is implemented; production object storage/CDN remains future work. See [PROJECT_STATUS.md](PROJECT_STATUS.md) and [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).

Render Blueprint deployment setup is documented in [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md).

### Product catalog setup

The seed command creates the requested chicken, mutton, fish/seafood, prawn and egg SKU/package combinations and locally stored photo defaults where the cut is visually represented. New catalog SKUs still have no assumed selling price and remain inactive with zero stock until configured. In `/admin`, use **Product catalog** to set a price in paise, package label, variation-group key, subcategory and a verified primary image URL, then enable the SKU. Use **Inventory** to add stock. Keep the same variation-group key across sizes or egg pack quantities to show them as a customer-selectable group. Product details identify missing exact photos instead of reusing unrelated imagery. Some available fish/mince images do not verify species, and verified goat-specific mutton or boneless goat-cut photos are not bundled; Chicken Lollipop and Chicken Breast photos are user-provided. See `frontend/public/product-images/PHOTO-SOURCES.txt`.

## Run locally

### Backend

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
Copy-Item .env.example .env
python -m alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload
```

The API is available at `http://localhost:8000`; OpenAPI docs are at `/docs`. The default database is `sqlite:///./meatify.db`. To use PostgreSQL, set `DATABASE_URL` in `backend/.env`, for example `postgresql+psycopg://meatify:change-me@localhost:5432/meatify`.

For an existing catalog-only database, first mark its schema with `python -m alembic stamp 0001_catalog_baseline`, then run `python -m alembic upgrade head`. For an unversioned database created by the earlier full application, back it up and verify it matches revision `0002_existing_commerce_schema`, stamp that revision, and then upgrade to `head`. Do not stamp a revision unless the existing schema has been checked against it. Back up databases before stamping or migrating.

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Vite proxies `/api` requests to `http://localhost:8000`. Set `VITE_API_BASE_URL` to an absolute API URL when deploying the frontend separately.

### Verification

```powershell
cd backend
pytest
cd ..\frontend
npm test
npm run build
```

Do not put real credentials in `.env.example` or commit local `.env` files.

## Technology

- Frontend: React 18, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query and Axios.
- Backend: Python 3.11+, FastAPI, SQLAlchemy 2, Pydantic Settings and pytest.
- Database: PostgreSQL in deployed environments; SQLite is for local development and tests.

Frontend resolved versions are recorded in `frontend/package-lock.json`; backend compatibility ranges are declared in `backend/pyproject.toml`.

See [ARCHITECTURE.md](ARCHITECTURE.md), [DATABASE_DESIGN.md](DATABASE_DESIGN.md), [API_DOCUMENTATION.md](API_DOCUMENTATION.md) and [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md).
