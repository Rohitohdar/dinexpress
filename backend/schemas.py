from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict

from .models import OrderStatus, PaymentMode, UserRole


class UserBase(BaseModel):
    name: str
    email: str


class UserCreate(UserBase):
    password: str
    role: UserRole = UserRole.USER


class UserLogin(BaseModel):
    email: str
    password: str


class UserRead(UserBase):
    id: int
    role: UserRole
    loyalty_points: int
    model_config = ConfigDict(from_attributes=True)


class RestaurantBase(BaseModel):
    name: str
    description: Optional[str] = None
    location: Optional[str] = None


class RestaurantCreate(RestaurantBase):
    owner_id: int


class RestaurantUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    location: Optional[str] = None
    is_active: Optional[bool] = None


class RestaurantRead(RestaurantBase):
    id: int
    is_active: bool
    owner_id: int
    model_config = ConfigDict(from_attributes=True)


class TableBase(BaseModel):
    name: str
    capacity: int


class TableCreate(TableBase):
    restaurant_id: int


class TableUpdate(BaseModel):
    name: Optional[str] = None
    capacity: Optional[int] = None
    is_active: Optional[bool] = None


class TableRead(TableBase):
    id: int
    restaurant_id: int
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


class MenuItemBase(BaseModel):
    name: str
    description: Optional[str] = None
    price: float
    prep_time_minutes: int


class MenuItemCreate(MenuItemBase):
    restaurant_id: int


class MenuItemUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    prep_time_minutes: Optional[int] = None
    is_available: Optional[bool] = None


class MenuItemRead(MenuItemBase):
    id: int
    restaurant_id: int
    is_available: bool
    model_config = ConfigDict(from_attributes=True)


class BookingItemCreate(BaseModel):
    menu_item_id: int
    quantity: int


class BookingItemRead(BaseModel):
    id: int
    menu_item_id: int
    quantity: int
    unit_price: float
    total_price: float
    prep_time_minutes: int
    model_config = ConfigDict(from_attributes=True)


class BookingCreate(BaseModel):
    user_id: int
    restaurant_id: int
    table_id: int
    booking_time: datetime
    items: List[BookingItemCreate]
    payment_mode: PaymentMode
    use_loyalty: bool = True
    origin: Optional[str] = None
    destination: Optional[str] = None


class BookingRead(BaseModel):
    id: int
    user_id: int
    restaurant_id: int
    table_id: int
    booking_time: datetime
    status: OrderStatus
    total_amount: float
    discount_amount: float
    final_amount: float
    payment_mode: PaymentMode
    travel_eta_minutes: Optional[int]
    prep_eta_minutes: Optional[int]
    created_at: datetime
    updated_at: datetime
    items: List[BookingItemRead]

    model_config = ConfigDict(from_attributes=True)


class PaymentSessionCreate(BaseModel):
    booking_id: int
    mode: PaymentMode


class PaymentRead(BaseModel):
    id: int
    booking_id: int
    amount: float
    mode: PaymentMode
    status: OrderStatus
    platform_fee: float
    restaurant_share: float
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PaymentCallback(BaseModel):
    payment_id: int
    status: OrderStatus


class PlatformConfigRead(BaseModel):
    platform_fee_percent: float


class PlatformConfigUpdate(BaseModel):
    platform_fee_percent: float
