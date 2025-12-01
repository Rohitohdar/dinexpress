import datetime as dt

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.database import Base, engine, SessionLocal
from backend.seed_data import seed
from backend.models import OrderStatus, PaymentMode


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    """Reset and seed the SQLite DB once for this test session.

    This uses the same file DB as the dev app, which is acceptable for this demo
    project. If you want isolation, point DATABASE_URL to a separate test DB
    when running pytest.
    """

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()

    yield


@pytest.fixture()
def client():
    return TestClient(app)


def login_as(client: TestClient, email: str, password: str = "password"):
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    return data["user"], data["access_token"]


def test_full_booking_flow_and_payment_callback(client: TestClient):
    """End-to-end: diner logs in, books, pays, and sees ETA + status updates."""

    # Log in as seeded diner user
    user, _ = login_as(client, "diner@dinexpress.local")

    # Pick a restaurant, table, and menu item
    r_resp = client.get("/api/restaurants/")
    assert r_resp.status_code == 200
    restaurants = r_resp.json()
    assert restaurants, "Expected at least one restaurant from seed data"
    restaurant_id = restaurants[0]["id"]

    # Get at least one menu item
    m_resp = client.get(f"/api/restaurants/{restaurant_id}/menu")
    assert m_resp.status_code == 200
    menu = m_resp.json()
    assert menu, "Expected at least one menu item from seed data"
    menu_item_id = menu[0]["id"]

    # Get an available table near now
    booking_time = dt.datetime.utcnow() + dt.timedelta(hours=1)
    iso_booking_time = booking_time.isoformat() + "Z"
    t_resp = client.get(
        f"/api/restaurants/{restaurant_id}/tables/availability",
        params={"booking_time": iso_booking_time},
    )
    assert t_resp.status_code == 200
    tables = t_resp.json()
    assert tables, "Expected at least one available table"
    table_id = tables[0]["id"]

    # Create booking with one pre-order item
    b_resp = client.post(
        "/api/bookings",
        json={
            "user_id": user["id"],
            "restaurant_id": restaurant_id,
            "table_id": table_id,
            "booking_time": iso_booking_time,
            "payment_mode": PaymentMode.FULL.value,
            "use_loyalty": True,
            "origin": "Home",
            "destination": "Restaurant",
            "items": [
                {"menu_item_id": menu_item_id, "quantity": 1},
            ],
        },
    )
    assert b_resp.status_code == 200, b_resp.text
    booking = b_resp.json()

    assert booking["total_amount"] >= booking["final_amount"] > 0
    # ETAs should be computed
    assert booking["prep_eta_minutes"] is not None
    assert booking["travel_eta_minutes"] is not None

    # Create payment session
    p_resp = client.post(
        "/api/payments/session",
        json={"booking_id": booking["id"], "mode": PaymentMode.FULL.value},
    )
    assert p_resp.status_code == 200, p_resp.text
    payment = p_resp.json()

    # Simulate gateway callback marking payment as PAID
    cb_resp = client.post(
        "/api/payment/callback",
        json={"payment_id": payment["id"], "status": OrderStatus.PAID.value},
    )
    assert cb_resp.status_code == 200, cb_resp.text
    updated_payment = cb_resp.json()
    assert updated_payment["status"] == OrderStatus.PAID.value

    # Verify booking status reflects payment
    me_resp = client.get(f"/api/bookings/me?user_id={user['id']}")
    assert me_resp.status_code == 200
    my_bookings = me_resp.json()
    matched = next((b for b in my_bookings if b["id"] == booking["id"]), None)
    assert matched is not None
    assert matched["status"] in [OrderStatus.PAID.value, OrderStatus.COMPLETED.value]


def test_admin_revenue_and_platform_fee_config(client: TestClient):
    """Admin can see revenue numbers and configure platform fee (5% default)."""

    admin, _ = login_as(client, "admin@dinexpress.local", password="admin")
    assert admin["role"] == "ADMIN"

    # Check platform fee default
    cfg_resp = client.get("/api/admin/config/platform-fee")
    assert cfg_resp.status_code == 200
    cfg = cfg_resp.json()
    assert cfg["platform_fee_percent"] == pytest.approx(5.0)

    # Revenue endpoint should be reachable and return numeric totals
    rev_resp = client.get("/api/admin/revenue")
    assert rev_resp.status_code == 200
    rev = rev_resp.json()
    assert "total_collected" in rev
    assert "total_platform_fee" in rev
    assert "total_restaurant_share" in rev

    # Totals should be non-negative numbers
    assert rev["total_collected"] >= 0
    assert rev["total_platform_fee"] >= 0
    assert rev["total_restaurant_share"] >= 0


def test_loyalty_discount_applies_after_5_completed_bookings(client: TestClient):
    """After 5 completed bookings, the next booking should get a loyalty discount."""

    user, _ = login_as(client, "diner@dinexpress.local")

    # Common restaurant/menu/table setup
    r_resp = client.get("/api/restaurants/")
    assert r_resp.status_code == 200
    restaurants = r_resp.json()
    assert restaurants
    restaurant_id = restaurants[0]["id"]

    m_resp = client.get(f"/api/restaurants/{restaurant_id}/menu")
    assert m_resp.status_code == 200
    menu = m_resp.json()
    assert menu
    menu_item_id = menu[0]["id"]

    # Use an arbitrary future time and offset each booking by 1 hour to avoid conflicts
    base_time = dt.datetime.utcnow() + dt.timedelta(hours=2)

    def create_booking_at(offset_hours: int):
        when = base_time + dt.timedelta(hours=offset_hours)
        iso = when.isoformat() + "Z"
        b_resp = client.post(
            "/api/bookings",
            json={
                "user_id": user["id"],
                "restaurant_id": restaurant_id,
                "table_id": 1,  # seeded table; time windows are offset
                "booking_time": iso,
                "payment_mode": PaymentMode.FULL.value,
                "use_loyalty": True,
                "origin": None,
                "destination": None,
                "items": [
                    {"menu_item_id": menu_item_id, "quantity": 1},
                ],
            },
        )
        assert b_resp.status_code == 200, b_resp.text
        return b_resp.json()

    def complete_booking(booking_id: int):
        resp = client.patch(
            f"/api/bookings/{booking_id}/status",
            json={"status": OrderStatus.COMPLETED.value},
        )
        assert resp.status_code == 200, resp.text

    # Create and complete 5 bookings
    for i in range(5):
        b = create_booking_at(i)
        complete_booking(b["id"])

    # 6th booking should now receive a loyalty discount (10%)
    b6 = create_booking_at(6)
    assert b6["discount_amount"] > 0
    expected_final = b6["total_amount"] * 0.9
    assert b6["final_amount"] == pytest.approx(expected_final, rel=1e-3)


def test_owner_crud_tables_and_menu_items(client: TestClient):
    """Owner endpoints for tables and menu items support basic CRUD operations."""

    # Use admin restaurant listing to pick a restaurant (owned by the seeded owner)
    r_resp = client.get("/api/admin/restaurants")
    assert r_resp.status_code == 200
    restaurants = r_resp.json()
    assert restaurants
    restaurant_id = restaurants[0]["id"]

    # Create a table
    t_resp = client.post(
        f"/api/owner/restaurants/{restaurant_id}/tables",
        json={"name": "TestT", "capacity": 2},
    )
    assert t_resp.status_code == 200, t_resp.text
    table = t_resp.json()
    table_id = table["id"]

    # Create a menu item
    m_resp = client.post(
        f"/api/owner/restaurants/{restaurant_id}/menu",
        json={
            "name": "Test Item",
            "description": "For tests",
            "price": 9.99,
            "prep_time_minutes": 10,
        },
    )
    assert m_resp.status_code == 200, m_resp.text
    item = m_resp.json()
    item_id = item["id"]

    # Update the menu item (e.g., mark unavailable)
    u_resp = client.put(
        f"/api/owner/menu/{item_id}",
        json={"is_available": False},
    )
    assert u_resp.status_code == 200, u_resp.text
    updated = u_resp.json()
    assert updated["is_available"] is False

    # Delete the table
    d_resp = client.delete(f"/api/owner/tables/{table_id}")
    assert d_resp.status_code == 200, d_resp.text
    assert d_resp.json().get("ok") is True
