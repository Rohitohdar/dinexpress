from sqlalchemy.orm import Session

from ..models import Booking, OrderStatus, User

LOYALTY_THRESHOLD = 5
LOYALTY_DISCOUNT_PERCENT = 10.0  # percent discount after threshold


def get_loyalty_discount_percent(db: Session, user_id: int) -> float:
    """Return loyalty discount percent for a user based on completed visits.

    This implements a simple rule: after LOYALTY_THRESHOLD completed bookings,
    the user gets LOYALTY_DISCOUNT_PERCENT discount on the booking.
    """

    completed_count = (
        db.query(Booking)
        .filter(Booking.user_id == user_id)
        .filter(Booking.status == OrderStatus.COMPLETED)
        .count()
    )

    if completed_count >= LOYALTY_THRESHOLD:
        return LOYALTY_DISCOUNT_PERCENT
    return 0.0


def add_loyalty_points(db: Session, user: User, booking_amount: float) -> None:
    """Very simple loyalty points calculation.

    For now we give 1 loyalty point per currency unit spent in final_amount.
    """

    user.loyalty_points += int(booking_amount)
    db.add(user)
