from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..dependencies import get_current_admin
from ..models import Payment, PlatformConfig, Restaurant, User


router = APIRouter(prefix="/api/admin", tags=["admin"])


# Restaurants management

@router.get("/restaurants", response_model=list[schemas.RestaurantRead])
def list_restaurants(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    return db.query(Restaurant).all()


@router.post("/restaurants", response_model=schemas.RestaurantRead)
def create_restaurant(payload: schemas.RestaurantCreate, db: Session = Depends(get_db)):
    restaurant = Restaurant(
        name=payload.name,
        description=payload.description,
        location=payload.location,
        owner_id=payload.owner_id,
    )
    db.add(restaurant)
    db.commit()
    db.refresh(restaurant)
    return restaurant


@router.put("/restaurants/{restaurant_id}", response_model=schemas.RestaurantRead)
def update_restaurant(
    restaurant_id: int,
    payload: schemas.RestaurantUpdate,
    db: Session = Depends(get_db),
):
    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(restaurant, key, value)

    db.add(restaurant)
    db.commit()
    db.refresh(restaurant)
    return restaurant


@router.delete("/restaurants/{restaurant_id}")
def delete_restaurant(restaurant_id: int, db: Session = Depends(get_db)):
    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    db.delete(restaurant)
    db.commit()
    return {"ok": True}


# Users management

@router.get("/users", response_model=list[schemas.UserRead])
def list_users(db: Session = Depends(get_db)):
    return db.query(User).all()


# Revenue and platform fee

@router.get("/revenue")
def get_revenue(db: Session = Depends(get_db)):
    total_platform_fee = db.query(func.coalesce(func.sum(Payment.platform_fee), 0)).scalar()
    total_restaurant_share = db.query(func.coalesce(func.sum(Payment.restaurant_share), 0)).scalar()
    total_payments = db.query(func.coalesce(func.sum(Payment.amount), 0)).scalar()

    return {
        "total_platform_fee": float(total_platform_fee or 0),
        "total_restaurant_share": float(total_restaurant_share or 0),
        "total_collected": float(total_payments or 0),
    }


@router.get("/config/platform-fee", response_model=schemas.PlatformConfigRead)
def get_platform_fee(db: Session = Depends(get_db)):
    config = db.query(PlatformConfig).first()
    if not config:
        config = PlatformConfig(platform_fee_percent=5.0)
        db.add(config)
        db.commit()
        db.refresh(config)
    return schemas.PlatformConfigRead(platform_fee_percent=config.platform_fee_percent)


@router.put("/config/platform-fee", response_model=schemas.PlatformConfigRead)
def update_platform_fee(
    payload: schemas.PlatformConfigUpdate,
    db: Session = Depends(get_db),
):
    config = db.query(PlatformConfig).first()
    if not config:
        config = PlatformConfig(platform_fee_percent=payload.platform_fee_percent)
    else:
        config.platform_fee_percent = payload.platform_fee_percent

    db.add(config)
    db.commit()
    db.refresh(config)
    return schemas.PlatformConfigRead(platform_fee_percent=config.platform_fee_percent)


# Refunds

@router.post("/payments/{payment_id}/refund", response_model=schemas.PaymentRead)
def refund_payment(payment_id: int, db: Session = Depends(get_db)):
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    from ..services.payments_dummy import update_payment_status
    from ..models import OrderStatus

    updated = update_payment_status(db, payment, OrderStatus.REFUNDED)
    return updated
