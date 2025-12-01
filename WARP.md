# WARP.md

This file provides guidance to WARP (warp.dev) when working with code in this repository.

## Commands

### Backend: setup & run

Create a virtual environment and install dependencies (from the project root `dinexpress`):

```bash
python -m venv .venv
. .venv/Scripts/Activate.ps1  # PowerShell on Windows
# source .venv/bin/activate   # macOS / Linux

pip install "fastapi[all]" uvicorn sqlalchemy pydantic
```

Start the FastAPI server (from the project root):

```bash
uvicorn backend.main:app --reload
```

The API is served at `http://localhost:8000`.

Seed the SQLite database (creates sample users, restaurants, tables, menu items):

```bash
python -m backend.seed_data
```

This populates `dinexpress.db` in the project root with demo data.

### Frontend: static dev server

Serve the static frontend over HTTP to avoid file-URL/CORS issues:

```bash
cd frontend
python -m http.server 5173
```

Then open:

- Home: `http://localhost:5173/index.html`
- Login: `http://localhost:5173/login.html`
- Dashboard: `http://localhost:5173/dashboard.html`

Make sure the backend is running on `http://localhost:8000` (this base URL is hard-coded in `frontend/script.js`).

### Tests and linting

There is currently no automated test suite or linting configuration checked into this repo. If you introduce tests (for example with `pytest`) or linters (e.g. Ruff/flake8), add the canonical commands to this section.

## Architecture overview

### High-level

DineXpress is a small full-stack demo for a restaurant booking platform:

- **Backend**: FastAPI application with SQLite + SQLAlchemy for persistence and Pydantic models for request/response validation.
- **Frontend**: Static HTML/CSS/vanilla JS app that talks to the backend via the Fetch API.
- **Domain**: Users, restaurants, tables, menu items, bookings, and payments, plus loyalty points and a configurable platform fee.

### Backend structure

Backend code lives under `backend/` and is organized into a fairly standard FastAPI layout:

- `backend/main.py`
  - Constructs the FastAPI app via `create_app()`.
  - Adds permissive CORS middleware for development.
  - Includes all routers from `backend/routes/*`.
  - Registers a `startup` event that runs `Base.metadata.create_all(bind=engine)` to ensure tables exist in SQLite.

- `backend/database.py`
  - Configures a SQLite database at `sqlite:///./dinexpress.db` using SQLAlchemy.
  - Exposes `engine`, `SessionLocal`, `Base = declarative_base()`, and a `get_db()` dependency that yields a session per request.
  - All route handlers that need the DB use `Depends(get_db)` to obtain a session.

- `backend/models.py`
  - Defines SQLAlchemy ORM models and enums for the core domain:
    - `User` with roles (`USER`, `OWNER`, `ADMIN`) and `loyalty_points`.
    - `Restaurant`, `Table`, and `MenuItem` tied together by FKs.
    - `Booking` and `BookingItem` representing a booking and its line items.
    - `Payment` representing payments against bookings.
    - `PlatformConfig` for configurable `platform_fee_percent`.
  - Relationships connect users to restaurants/bookings, restaurants to tables/menu items/bookings, bookings to items and payments, etc.

- `backend/schemas.py`
  - Pydantic models mirroring the ORM entities, used as `request` and `response_model` types in routers.
  - Includes DTOs such as `UserCreate`, `UserLogin`, `RestaurantCreate/Update/Read`, `BookingCreate/Read`, `PaymentSessionCreate`, `PaymentRead`, `PaymentCallback`, and platform config schemas.
  - `orm_mode = True` is set where models are returned directly from SQLAlchemy queries.

- `backend/services/`
  - `eta.py`
    - `calculate_prep_eta_minutes(db, booking)`: Computes prep ETA as sum of `(prep_time_minutes * quantity)` across items, scaled by a kitchen load factor (`1 + active_bookings/5`).
    - `get_travel_eta_minutes(origin, destination)`: Stub returning a fixed ETA depending on whether both endpoints are provided (placeholder for a real distance API).
  - `loyalty.py`
    - `get_loyalty_discount_percent(db, user_id)`: After 5 completed bookings, returns a 10% discount; otherwise 0%.
    - `add_loyalty_points(db, user, booking_amount)`: Adds integer points equal to `final_amount` to the user.
  - `payments_dummy.py`
    - `get_platform_fee_percent(db)`: Reads or lazily creates a `PlatformConfig` row; default fee is 5%.
    - `_calculate_amounts(booking, mode, fee_percent)`: Calculates payment `amount`, `platform_fee`, and `restaurant_share` for FULL or PARTIAL (50%) payments using `Decimal` for precision.
    - `create_payment_session(db, booking, mode)`: Creates a `Payment` record in `PENDING` status and returns it as a fake “session”.
    - `update_payment_status(db, payment, status)`: Updates payment status, adjusts the associated booking status (`PAID`, `PARTIALLY_PAID`, or `REFUNDED`), and commits the change.

- `backend/routes/`
  - All routers use the prefix `/api` and tag themselves according to their domain (e.g. `tags=["bookings"]`).
  - `auth.py`: Signup and login endpoints. Login returns a user payload consumed by the frontend and does not implement real authentication tokens.
  - `restaurants.py`: Public restaurant listing and detail endpoints used by the home and restaurant pages.
  - `tables.py` and `menu.py`: CRUD-style endpoints for managing tables and menu items (primarily for owners/admins or tooling).
  - `bookings.py`:
    - `POST /api/bookings`: Core booking creation flow. Validates user/restaurant/table, expands `BookingItem` rows from the requested menu items, calculates totals and loyalty discounts, calls `calculate_prep_eta_minutes` and `get_travel_eta_minutes`, and persists the booking.
    - `GET /api/bookings/me`: Lists bookings for a given `user_id` (used by the dashboard).
    - `GET /api/owner/bookings`: Lists bookings for a given `restaurant_id` for owner views.
    - `PATCH /api/bookings/{booking_id}/status`: Updates a booking’s status; when set to `COMPLETED`, triggers `add_loyalty_points`.
  - `payments.py`:
    - Defines a simple in-memory rate limiter per client IP for sensitive routes.
    - `POST /api/payments/session`: Uses `create_payment_session` to create a fake payment record for FULL or PARTIAL payments.
    - `GET /api/payments/{payment_id}`: Fetches a payment by ID.
    - `POST /api/payment/callback`: Rate-limited endpoint that validates the callback payload and allowed terminal statuses (`PAID`, `PARTIALLY_PAID`, `REFUNDED`), then calls `update_payment_status`.
  - `admin.py`:
    - Namespaces admin capabilities under `/api/admin`, including restaurant/user management, revenue views, platform fee configuration, and refunds.

- `backend/seed_data.py`
  - Seeds the database with an admin, owner, and diner user, two restaurants, tables, and example menu items.
  - Intended to be run once after migrations/table creation in local/dev environments.

### Backend cross-cutting flow: booking → payment → loyalty/ETAs

1. **Booking creation** (`POST /api/bookings`):
   - Validates references to `User`, `Restaurant`, `Table`, and `MenuItem`s.
   - Builds `Booking` and `BookingItem` rows and computes `total_amount`.
   - Fetches loyalty discount via `get_loyalty_discount_percent`; applies it to derive `discount_amount` and `final_amount`.
   - Computes `prep_eta_minutes` via `calculate_prep_eta_minutes` and `travel_eta_minutes` via `get_travel_eta_minutes`.
   - Persists and returns the booking.
2. **Payment session** (`POST /api/payments/session`):
   - Reads the booking and calls `create_payment_session` with the requested `PaymentMode` (FULL or PARTIAL, 50%).
   - Payment rows contain `amount`, `platform_fee`, and `restaurant_share` based on current `PlatformConfig`.
3. **Payment callback** (`POST /api/payment/callback`):
   - Simulates a gateway callback by receiving the desired terminal status.
   - `update_payment_status` updates both the payment row and associated booking status.
4. **Loyalty**:
   - When bookings are marked `COMPLETED`, `add_loyalty_points` increments the user’s `loyalty_points`.
   - Future bookings can receive loyalty discounts once the threshold of completed bookings is met.

### Frontend structure

Frontend assets live under `frontend/` and are entirely static:

- `index.html`, `login.html`, `dashboard.html`, `restaurant.html`, `booking.html` define the main pages.
- `styles.css` contains layout and visual styles.
- `script.js` is the single JS entry point:
  - Defines `API_BASE = "http://localhost:8000"` and a helper `apiRequest(path, options)` that wraps `fetch`, parses JSON, and surfaces error details from the backend.
  - Stores the current user in `localStorage` under a `dinexpress_user` key with helpers to get/set/clear.
  - Initializes the navbar with user name/role and login/logout links based on current user state.
  - Implements page-specific initializers selected via a `data-page` attribute on the `<body>` element:
    - **Home page**: Fetches `/api/restaurants/` and renders cards linking to `restaurant.html?restaurant_id={id}`.
    - **Auth page**: Handles login and signup forms, calling `/api/auth/signup` and `/api/auth/login`, then redirecting to `dashboard.html` on success.
    - **Dashboard page**: Requires a logged-in user, fetches `/api/bookings/me?user_id={user.id}`, and renders booking summaries including `prep_eta_minutes` and `travel_eta_minutes`.
    - **Restaurant page**: Loads restaurant details and menu, then submits booking forms to `/api/bookings`, followed by creating a payment session and invoking `/api/payment/callback` to simulate a successful payment, then redirects to the booking details view.
    - **Booking page**: Shows details for a specific booking derived from `/api/bookings/me`.

## Agent notes

- When adding or modifying backend endpoints, follow the existing pattern: define request/response schemas in `schemas.py`, business logic in `services/` where it can be reused, and thin route handlers under `routes/` that orchestrate between schemas, services, and models.
- Keep SQLAlchemy models and Pydantic schemas in sync, especially for new fields on entities like `Booking`, `Payment`, and `PlatformConfig`.
- Be mindful that the frontend assumes specific paths and response shapes (e.g. `/api/auth/login` returns an object containing a `user`); update `frontend/script.js` alongside any breaking API changes.
- SQLite is stored in `dinexpress.db` at the project root; schema changes require appropriate migration or re-seeding in local environments (potentially by deleting the DB and rerunning `backend/seed_data.py` for this demo project).
