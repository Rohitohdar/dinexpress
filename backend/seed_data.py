"""Seed script for DineXpress.

Run with:
    uvicorn backend.main:app --reload
Then in a separate shell:
    python -m backend.seed_data

This will create demo users, restaurants, tables, and menu items.
"""
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from .database import Base, engine, SessionLocal
from .models import (
    MenuItem,
    Restaurant,
    Table,
    User,
    UserRole,
)
from .utils.security import hash_password


def seed(db: Session) -> None:
    # Idempotent: only seed if no users exist
    if db.query(User).first():
        print("Seed data already present; skipping.")
        return

    admin = User(
        name="Admin",
        email="admin@dinexpress.local",
        password_hash=hash_password("admin"),
        role=UserRole.ADMIN,
    )
    owner = User(
        name="Owner",
        email="owner@dinexpress.local",
        password_hash=hash_password("password"),
        role=UserRole.OWNER,
    )
    user = User(
        name="Diner",
        email="diner@dinexpress.local",
        password_hash=hash_password("password"),
        role=UserRole.USER,
    )

    db.add_all([admin, owner, user])
    db.flush()

    r1 = Restaurant(
        name="Neon Noodles",
        description="Pan-Asian comfort food with fast service.",
        location="Downtown",
        owner_id=owner.id,
    )
    r2 = Restaurant(
        name="Skyline Grill",
        description="Rooftop burgers & grills.",
        location="Riverside",
        owner_id=owner.id,
    )
    db.add_all([r1, r2])
    db.flush()

    tables = [
        Table(restaurant_id=r1.id, name="T1", capacity=2),
        Table(restaurant_id=r1.id, name="T2", capacity=4),
        Table(restaurant_id=r2.id, name="R1", capacity=2),
        Table(restaurant_id=r2.id, name="R2", capacity=4),
    ]
    db.add_all(tables)

    menu_items = [
        MenuItem(
            restaurant_id=r1.id,
            name="Chili Garlic Ramen",
            description="Rich broth, soft egg, chili oil.",
            price=12.5,
            prep_time_minutes=18,
        ),
        MenuItem(
            restaurant_id=r1.id,
            name="Gyoza Plate",
            description="Pan-fried dumplings.",
            price=8.0,
            prep_time_minutes=10,
        ),
        MenuItem(
            restaurant_id=r2.id,
            name="Smoky Double Burger",
            description="Two patties, cheddar, secret sauce.",
            price=14.0,
            prep_time_minutes=20,
        ),
        MenuItem(
            restaurant_id=r2.id,
            name="Truffle Fries",
            description="Crispy fries, truffle oil.",
            price=7.0,
            prep_time_minutes=12,
        ),
    ]
    db.add_all(menu_items)

    db.commit()
    print("Seed data created.")


def main() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()


if __name__ == "__main__":
    main()
