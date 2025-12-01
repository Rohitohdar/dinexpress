# DineXpress

DineXpress is a small full-stack demo that simulates a smart restaurant booking
platform with:

- FastAPI + SQLite backend
- HTML/CSS/Vanilla JS frontend (Fetch API)
- Dummy payments (full + 50% partial) with a fake callback
- Meal prep ETA and travel ETA stubs
- Loyalty discounts and platform fees

> NOTE: This project is a sandbox. No real payment provider is used.

---

## 1. Running the backend

### 1.1. Create a virtualenv and install dependencies

```bash
python -m venv .venv
. .venv/Scripts/Activate.ps1  # on PowerShell (Windows)
# source .venv/bin/activate   # on macOS / Linux

pip install "fastapi[all]" uvicorn sqlalchemy pydantic
```

### 1.2. Start the API server

From the project root (`dinexpress`):

```bash
uvicorn backend.main:app --reload
```

The API will be available at `http://localhost:8000`.

---

## 2. Seeding the database

With the virtualenv active and from the project root:

```bash
python -m backend.seed_data
```

This creates:

- Admin user: `admin@dinexpress.local` / password `admin`
- Owner user: `owner@dinexpress.local` / password `password`
- Diner user: `diner@dinexpress.local` / password `password`
- Two restaurants, a few tables, and sample menu items

---

## 3. Running the frontend

You can open the static HTML files directly in a browser, or serve them via a
simple HTTP server to avoid CORS/file-URL issues.

From the `frontend` directory:

```bash
cd frontend
python -m http.server 5173
```

Then open:

- Home: `http://localhost:5173/index.html`
- Login: `http://localhost:5173/login.html`
- Dashboard: `http://localhost:5173/dashboard.html`

Make sure the backend is running on `http://localhost:8000` (as configured in
`frontend/script.js`).

---

## 4. Core flows

### 4.1. User flow

1. Go to **Login** and sign up or log in (credentials above).
2. Browse restaurants on the **Home** page.
3. Click **View** to open a restaurant page.
4. Enter a table ID, menu item ID, quantity, booking time, and payment mode
   (FULL or PARTIAL).
5. Submit the form.
6. The frontend will:
   - Create a booking with pre-order items
   - Create a dummy payment session
   - Call the fake `/api/payment/callback` endpoint
   - Redirect you to the booking details page with prep + travel ETAs

### 4.2. Restaurant owner features

Owner CRUD endpoints (tables, menu, bookings) are exposed under `/api/owner/*`
paths and can be exercised via API clients such as curl/Postman.

### 4.3. Admin features

Admin endpoints are namespaced under `/api/admin`:

- Manage restaurants: `/api/admin/restaurants` (CRUD)
- Manage users: `/api/admin/users`
- View revenue: `/api/admin/revenue`
- Configure platform fee: `/api/admin/config/platform-fee`
- Process refunds: `/api/admin/payments/{payment_id}/refund`

---

## 5. Business logic summary

- **Payment modes**: `FULL` or `PARTIAL` (50% of final amount).
- **Platform fee**: Default 5%, configurable via `PlatformConfig` and admin API.
- **Restaurant share**: `amount - platform_fee` per payment.
- **Order statuses**: `PENDING`, `PARTIALLY_PAID`, `PAID`, `IN_PREP`,
  `READY`, `COMPLETED`, `CANCELLED`, `REFUNDED`.
- **Prep ETA**: `sum(prep_time_minutes * quantity) × kitchen_load_factor` where
  `kitchen_load_factor = 1 + active_bookings / 5`.
- **Travel ETA**: simple stub in `backend/services/eta.py`.
- **Loyalty**: after 5 completed bookings, users get a 10% discount applied to
  future bookings when `use_loyalty` is true.

---

## 6. Next steps

- Add real authentication (JWT or sessions).
- Replace the dummy payment service with Stripe/Razorpay in test mode.
- Expand owner/admin dashboards with dedicated frontend pages.
