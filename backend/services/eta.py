from typing import Optional
import random

from sqlalchemy.orm import Session

from ..models import Booking, OrderStatus


def calculate_prep_eta_minutes(db: Session, booking: Booking) -> int:
    """Simple kitchen-load algorithm with realistic variance.

    - Base prep time is the sum of (item.prep_time_minutes * quantity)
    - Kitchen load factor is 1 + number_of_active_bookings / 5
    - Add variance (±10% random)
    - Final ETA is base_prep_time * load_factor, rounded to nearest int
    """

    base_prep = 0
    for item in booking.items:
        base_prep += item.prep_time_minutes * item.quantity

    if base_prep <= 0:
        base_prep = 15

    active_bookings = (
        db.query(Booking)
        .filter(Booking.restaurant_id == booking.restaurant_id)
        .filter(Booking.status.in_([
            OrderStatus.PENDING,
            OrderStatus.PARTIALLY_PAID,
            OrderStatus.PAID,
            OrderStatus.IN_PREP,
        ]))
        .count()
    )

    load_factor = 1.0 + (active_bookings / 5.0)
    # Add ±10% variance
    variance = random.uniform(0.9, 1.1)
    final_eta = base_prep * load_factor * variance
    return int(round(final_eta))


def get_travel_eta_minutes(
    origin: Optional[str] = None,
    destination: Optional[str] = None,
) -> int:
    """Simulate travel ETA with configurable distance matrix.
    
    Simple distance simulator:
    - If no origin/destination: return generic 12 min
    - If both provided: simulate realistic travel time (15-25 min)
    - Add variance for realism
    """

    if not origin or not destination:
        # No location data; return generic ETA
        return random.randint(10, 14)
    
    # Simulate a simple "distance" based on origin/destination strings
    # In production, this would call Google Distance Matrix API or similar
    origin_lower = origin.lower()
    destination_lower = destination.lower()
    
    # Simulate different distances based on keywords
    if "home" in origin_lower or "office" in origin_lower:
        if "downtown" in destination_lower or "center" in destination_lower:
            base_time = 18  # medium distance
        elif "riverside" in destination_lower:
            base_time = 22  # further
        else:
            base_time = 15  # average
    else:
        base_time = random.randint(12, 20)
    
    # Add ±15% variance for realism
    variance = random.uniform(0.85, 1.15)
    return int(round(base_time * variance))
