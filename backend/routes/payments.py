from time import time

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..models import Booking, Payment
from ..services.payments_dummy import create_payment_session, update_payment_status
from ..models import OrderStatus


router = APIRouter(prefix="/api", tags=["payments"])

_RATE_LIMIT_WINDOW = 60  # seconds
_RATE_LIMIT_MAX = 20      # max sensitive calls per window
_rate_buckets: dict[str, dict[str, float | int]] = {}


def _rate_limit(key: str):
  now = time()
  bucket = _rate_buckets.get(key)
  if not bucket or now - bucket["start"] > _RATE_LIMIT_WINDOW:
    _rate_buckets[key] = {"start": now, "count": 1}
    return

  if bucket["count"] >= _RATE_LIMIT_MAX:
    raise HTTPException(status_code=429, detail="Too many payment requests. Please slow down.")

  bucket["count"] += 1


@router.post("/payments/session", response_model=schemas.PaymentRead)
def create_session(
    payload: schemas.PaymentSessionCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    _rate_limit(request.client.host or "session")

    booking = db.query(Booking).filter(Booking.id == payload.booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    payment = create_payment_session(db, booking, payload.mode)
    return payment


@router.get("/payments/{payment_id}", response_model=schemas.PaymentRead)
def get_payment(payment_id: int, db: Session = Depends(get_db)):
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    return payment


@router.post("/payment/callback", response_model=schemas.PaymentRead)
def payment_callback(
    payload: schemas.PaymentCallback,
    request: Request,
    db: Session = Depends(get_db),
):
    _rate_limit(request.client.host or "callback")

    payment = db.query(Payment).filter(Payment.id == payload.payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    # Allow only terminal payment statuses here for safety
    if payload.status not in (OrderStatus.PAID, OrderStatus.PARTIALLY_PAID, OrderStatus.REFUNDED):
        raise HTTPException(status_code=400, detail="Unsupported payment status in callback")

    updated = update_payment_status(db, payment, payload.status)
    return updated
