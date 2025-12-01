from decimal import Decimal

from sqlalchemy.orm import Session

from ..models import Booking, OrderStatus, Payment, PaymentMode, PlatformConfig


def get_platform_fee_percent(db: Session) -> float:
    config = db.query(PlatformConfig).first()
    if not config:
        config = PlatformConfig(platform_fee_percent=5.0)
        db.add(config)
        db.commit()
        db.refresh(config)
    return float(config.platform_fee_percent)


def _calculate_amounts(booking: Booking, mode: PaymentMode, fee_percent: float):
    full_amount = Decimal(str(booking.final_amount))
    if mode == PaymentMode.PARTIAL:
        amount = full_amount * Decimal("0.5")
    else:
        amount = full_amount

    platform_fee = (amount * Decimal(str(fee_percent))) / Decimal("100")
    restaurant_share = amount - platform_fee
    return amount, platform_fee, restaurant_share


def create_payment_session(
    db: Session,
    booking: Booking,
    mode: PaymentMode,
) -> Payment:
    """Create a fake payment session for FULL or PARTIAL payment.

    There is no real payment gateway here; we simply record the intent and
    return a Payment record that the frontend can treat as a payment session.
    """

    fee_percent = get_platform_fee_percent(db)
    amount, platform_fee, restaurant_share = _calculate_amounts(booking, mode, fee_percent)

    payment = Payment(
        booking_id=booking.id,
        amount=amount,
        mode=mode,
        status=OrderStatus.PENDING,
        platform_fee=platform_fee,
        restaurant_share=restaurant_share,
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)
    return payment


def update_payment_status(db: Session, payment: Payment, status: OrderStatus) -> Payment:
    payment.status = status
    db.add(payment)

    # Update booking status based on payment result
    if status in (OrderStatus.PAID, OrderStatus.PARTIALLY_PAID):
        if status == OrderStatus.PAID:
            payment.booking.status = OrderStatus.PAID
        else:
            payment.booking.status = OrderStatus.PARTIALLY_PAID
    elif status == OrderStatus.REFUNDED:
        payment.booking.status = OrderStatus.REFUNDED

    db.add(payment.booking)
    db.commit()
    db.refresh(payment)
    return payment
