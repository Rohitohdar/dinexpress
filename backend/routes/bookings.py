from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..models import (
    Booking,
    BookingItem,
    MenuItem,
    OrderStatus,
    PaymentMode,
    Restaurant,
    Table,
    User,
)
from ..services.eta import calculate_prep_eta_minutes, get_travel_eta_minutes
from ..services.loyalty import add_loyalty_points, get_loyalty_discount_percent


router = APIRouter(prefix="/api", tags=["bookings"])


class BookingStatusUpdate(BaseModel):
    status: OrderStatus


def _ensure_user_restaurant_table(
    db: Session,
    user_id: int,
    restaurant_id: int,
    table_id: int,
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    table = (
        db.query(Table)
        .filter(Table.id == table_id)
        .filter(Table.restaurant_id == restaurant_id)
        .first()
    )
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    return user, restaurant, table


@router.post("/bookings", response_model=schemas.BookingRead)
def create_booking(
    booking_in: schemas.BookingCreate,
    db: Session = Depends(get_db),
):
    user, restaurant, table = _ensure_user_restaurant_table(
        db,
        booking_in.user_id,
        booking_in.restaurant_id,
        booking_in.table_id,
    )

    # Build booking and items
    booking = Booking(
        user_id=user.id,
        restaurant_id=restaurant.id,
        table_id=table.id,
        booking_time=booking_in.booking_time,
        status=OrderStatus.PENDING,
        payment_mode=booking_in.payment_mode,
    )

    db.add(booking)

    subtotal = Decimal("0")
    for item_in in booking_in.items:
        menu_item = (
            db.query(MenuItem)
            .filter(MenuItem.id == item_in.menu_item_id)
            .filter(MenuItem.restaurant_id == restaurant.id)
            .first()
        )
        if not menu_item:
            raise HTTPException(status_code=404, detail=f"Menu item {item_in.menu_item_id} not found")

        unit_price = Decimal(str(menu_item.price))
        total_price = unit_price * item_in.quantity
        subtotal += total_price

        b_item = BookingItem(
            booking=booking,
            menu_item_id=menu_item.id,
            quantity=item_in.quantity,
            unit_price=unit_price,
            total_price=total_price,
            prep_time_minutes=menu_item.prep_time_minutes,
        )
        db.add(b_item)

    # Loyalty discount
    discount_amount = Decimal("0")
    if booking_in.use_loyalty:
        discount_percent = get_loyalty_discount_percent(db, user.id)
        if discount_percent > 0:
            discount_amount = (subtotal * Decimal(str(discount_percent))) / Decimal("100")

    final_amount = subtotal - discount_amount

    booking.total_amount = subtotal
    booking.discount_amount = discount_amount
    booking.final_amount = final_amount

    # Compute ETAs
    db.flush()  # so that booking has items attached
    prep_eta = calculate_prep_eta_minutes(db, booking)
    travel_eta = get_travel_eta_minutes(booking_in.origin, booking_in.destination)

    booking.prep_eta_minutes = prep_eta
    booking.travel_eta_minutes = travel_eta

    db.add(booking)
    db.commit()
    db.refresh(booking)

    # Award loyalty points on confirmed bookings later (after successful payment)
    return booking


@router.get("/bookings/me", response_model=list[schemas.BookingRead])
def list_my_bookings(user_id: int, db: Session = Depends(get_db)):
    return (
        db.query(Booking)
        .filter(Booking.user_id == user_id)
        .order_by(Booking.booking_time.desc())
        .all()
    )


@router.get("/owner/bookings", response_model=list[schemas.BookingRead])
def list_restaurant_bookings(restaurant_id: int, db: Session = Depends(get_db)):
    return (
        db.query(Booking)
        .filter(Booking.restaurant_id == restaurant_id)
        .order_by(Booking.booking_time.desc())
        .all()
    )


@router.patch("/bookings/{booking_id}/status", response_model=schemas.BookingRead)
def update_booking_status(
    booking_id: int,
    status_in: BookingStatusUpdate,
    db: Session = Depends(get_db),
):
    booking = db.query(Booking).filter(Booking.id == booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    new_status = status_in.status

    booking.status = new_status
    db.add(booking)

    # If booking completed, award loyalty points
    if new_status == OrderStatus.COMPLETED:
        add_loyalty_points(db, booking.user, float(booking.final_amount))

    db.commit()
    db.refresh(booking)
    return booking
