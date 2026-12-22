from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class RestaurantOut(BaseModel):
    """Serialized restaurant record with optional ETA."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    city: str
    cuisine: str
    description: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    estimated_minutes: int | None = None
    eta_available: bool = False
    eta_note: str = "Delivery ETA unavailable: user location coordinates not provided."


class PaginatedRestaurantsResponse(BaseModel):
    """Paginated list of restaurants."""

    items: list[RestaurantOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class DishOut(BaseModel):
    """Serialized dish record."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str] | None
    price: int
    prep_minutes: int
    rating: float
    is_available: bool


class RestaurantMenuResponse(BaseModel):
    """Restaurant details alongside its filtered menu dishes."""

    restaurant: RestaurantOut
    items: list[DishOut]


class CartItemAddRequest(BaseModel):
    """Payload for POST /api/cart/items."""

    dish_id: str = Field(..., min_length=1, max_length=16)
    quantity: int = Field(default=1, ge=1, le=20)
    allow_over_budget: bool = False


class CartItemUpdateRequest(BaseModel):
    """Payload for PUT /api/cart/items/{item_id}."""

    quantity: int = Field(..., ge=1, le=20)
    allow_over_budget: bool = False


class CartItemOut(BaseModel):
    """Serialized cart item with dish details."""

    id: int
    dish_id: str
    dish_name: str
    veg_type: str
    jain_friendly: bool
    unit_price: int
    quantity: int
    line_total: int
    is_available: bool


class CartOut(BaseModel):
    """Serialized user shopping cart with backend-computed totals."""

    id: int | None = None
    restaurant_id: str | None = None
    restaurant_name: str | None = None
    items: list[CartItemOut] = Field(default_factory=list)
    subtotal: int = 0
    delivery_fee: int = 0
    taxes: int = 0
    total: int = 0
    estimated_minutes: int | None = None
    eta_available: bool = False
    eta_note: str = "Delivery ETA unavailable: user location coordinates not provided."


class OrderCreateRequest(BaseModel):
    """Optional overrides when placing an order from the current cart."""

    delivery_address: str | None = Field(default=None, max_length=500)
    delivery_city: str | None = Field(default=None, max_length=120)
    delivery_phone: str | None = Field(default=None, max_length=30)
    payment_method: str = Field(default="COD_SIMULATED", max_length=30)
    save_address: bool = False
    require_address: bool = False
    user_lat: float | None = None
    user_lng: float | None = None
    allow_over_budget: bool = False


class OrderItemOut(BaseModel):
    """Serialized order line item (price snapshot)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    dish_id: str
    dish_name: str
    unit_price: int
    quantity: int
    line_total: int


class OrderEventOut(BaseModel):
    """Serialized order status transition event."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    note: str
    created_at: datetime


class OrderOut(BaseModel):
    """Serialized simulated order."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    restaurant_id: str
    restaurant_name: str
    status: str
    subtotal: int
    delivery_fee: int
    taxes: int
    total: int
    delivery_address: str | None
    delivery_city: str
    delivery_phone: str | None = None
    payment_method: str = "COD_SIMULATED"
    payment_status: str = "SIMULATED"
    estimated_minutes: int | None
    created_at: datetime
    updated_at: datetime
    items: list[OrderItemOut]
    events: list[OrderEventOut]
