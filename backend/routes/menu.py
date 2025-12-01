from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import schemas
from ..database import get_db
from ..dependencies import get_current_owner
from ..models import MenuItem, Restaurant, User


router = APIRouter(prefix="/api", tags=["menu"])


@router.get("/restaurants/{restaurant_id}/menu", response_model=list[schemas.MenuItemRead])
def list_menu_items(restaurant_id: int, db: Session = Depends(get_db)):
    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    items = (
        db.query(MenuItem)
        .filter(MenuItem.restaurant_id == restaurant_id)
        .filter(MenuItem.is_available == True)
        .all()
    )
    return items


# Owner CRUD for menu items

@router.post("/owner/restaurants/{restaurant_id}/menu", response_model=schemas.MenuItemRead)
def create_menu_item(
    restaurant_id: int,
    item_in: schemas.MenuItemBase,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_owner),
):
    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    item = MenuItem(
        restaurant_id=restaurant_id,
        name=item_in.name,
        description=item_in.description,
        price=item_in.price,
        prep_time_minutes=item_in.prep_time_minutes,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.put("/owner/menu/{item_id}", response_model=schemas.MenuItemRead)
def update_menu_item(item_id: int, item_in: schemas.MenuItemUpdate, db: Session = Depends(get_db)):
    item = db.query(MenuItem).filter(MenuItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Menu item not found")

    data = item_in.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(item, key, value)

    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/owner/menu/{item_id}")
def delete_menu_item(item_id: int, db: Session = Depends(get_db)):
    item = db.query(MenuItem).filter(MenuItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Menu item not found")

    db.delete(item)
    db.commit()
    return {"ok": True}
