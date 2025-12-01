from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..dependencies import get_current_owner
from ..models import Booking, OrderStatus, Restaurant, Table, User


router = APIRouter(prefix="/api", tags=["tables"])


@router.get("/restaurants/{restaurant_id}/tables/availability", response_model=list[schemas.TableRead])
def get_table_availability(
    restaurant_id: int,
    booking_time: datetime,
    db: Session = Depends(get_db),
):
    """Return tables that are not booked around the requested time.

    For simplicity, bookings block a 2-hour window around booking_time.
    """

    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    window_start = booking_time - timedelta(hours=1)
    window_end = booking_time + timedelta(hours=1)

    active_statuses = [
        OrderStatus.PENDING,
        OrderStatus.PARTIALLY_PAID,
        OrderStatus.PAID,
        OrderStatus.IN_PREP,
        OrderStatus.READY,
    ]

    booked_table_ids = {
        b.table_id
        for b in db.query(Booking)
        .filter(Booking.restaurant_id == restaurant_id)
        .filter(Booking.status.in_(active_statuses))
        .filter(Booking.booking_time >= window_start)
        .filter(Booking.booking_time <= window_end)
        .all()
    }

    tables = (
        db.query(Table)
        .filter(Table.restaurant_id == restaurant_id)
        .filter(Table.is_active == True)
        .all()
    )

    available = [t for t in tables if t.id not in booked_table_ids]
    return available


@router.get("/restaurants/{restaurant_id}/tables/next-available")
def get_next_available_table(
    restaurant_id: int,
    from_time: datetime,
    db: Session = Depends(get_db),
):
    """Return a crude "next available" time for any table at the restaurant."""

    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    # Look at the latest active booking and assume availability 2 hours after
    active_statuses = [
        OrderStatus.PENDING,
        OrderStatus.PARTIALLY_PAID,
        OrderStatus.PAID,
        OrderStatus.IN_PREP,
        OrderStatus.READY,
    ]

    last_booking = (
        db.query(Booking)
        .filter(Booking.restaurant_id == restaurant_id)
        .filter(Booking.status.in_(active_statuses))
        .order_by(Booking.booking_time.desc())
        .first()
    )

    if not last_booking or last_booking.booking_time <= from_time:
        return {"next_available_time": from_time}

    estimate = last_booking.booking_time + timedelta(hours=2)
    return {"next_available_time": estimate}


# Owner CRUD for tables

@router.post("/owner/restaurants/{restaurant_id}/tables", response_model=schemas.TableRead)
def create_table(
    restaurant_id: int,
    table_in: schemas.TableBase,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_owner),
):
    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    table = Table(
        restaurant_id=restaurant_id,
        name=table_in.name,
        capacity=table_in.capacity,
    )
    db.add(table)
    db.commit()
    db.refresh(table)
    return table


@router.put("/owner/tables/{table_id}", response_model=schemas.TableRead)
def update_table(table_id: int, table_in: schemas.TableUpdate, db: Session = Depends(get_db)):
    table = db.query(Table).filter(Table.id == table_id).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    data = table_in.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(table, key, value)

    db.add(table)
    db.commit()
    db.refresh(table)
    return table


@router.delete("/owner/tables/{table_id}")
def delete_table(table_id: int, db: Session = Depends(get_db)):
    table = db.query(Table).filter(Table.id == table_id).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    db.delete(table)
    db.commit()
    return {"ok": True}
