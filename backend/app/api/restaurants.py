from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.commerce import (
    DishOut,
    PaginatedRestaurantsResponse,
    RestaurantMenuResponse,
    RestaurantOut,
)
from app.services.commerce_service import (
    _restaurant_to_out,
    get_restaurant_menu,
    get_restaurant_or_404,
    list_restaurants,
)

router = APIRouter(prefix="/api/restaurants", tags=["Restaurants"])


@router.get("", response_model=PaginatedRestaurantsResponse)
def get_restaurants(
    city: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    diet: str | None = Query(default=None),
    veg_only: bool = Query(default=False),
    jain_only: bool = Query(default=False),
    min_price_band: int | None = Query(default=None, ge=1, le=4),
    max_price_band: int | None = Query(default=None, ge=1, le=4),
    min_price: int | None = Query(default=None, ge=1),
    max_price: int | None = Query(default=None, ge=1),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    is_open: bool | None = Query(default=None),
    max_eta_minutes: int | None = Query(default=None, ge=1),
    search: str | None = Query(default=None),
    user_lat: float | None = Query(default=None),
    user_lng: float | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedRestaurantsResponse:
    """List and filter restaurants with pagination."""
    return list_restaurants(
        db,
        city=city,
        cuisine=cuisine,
        diet=diet,
        veg_only=veg_only,
        jain_only=jain_only,
        min_price_band=min_price_band,
        max_price_band=max_price_band,
        min_price=min_price,
        max_price=max_price,
        min_rating=min_rating,
        is_open=is_open,
        max_eta_minutes=max_eta_minutes,
        search=search,
        user_lat=user_lat,
        user_lng=user_lng,
        page=page,
        page_size=page_size,
    )


@router.get("/{restaurant_id}", response_model=RestaurantOut)
def get_restaurant(
    restaurant_id: str,
    user_lat: float | None = Query(default=None),
    user_lng: float | None = Query(default=None),
    db: Session = Depends(get_db),
) -> RestaurantOut:
    """Retrieve a single restaurant by ID."""
    restaurant = get_restaurant_or_404(db, restaurant_id)
    return _restaurant_to_out(db, restaurant, user_lat, user_lng)


@router.get("/{restaurant_id}/menu", response_model=RestaurantMenuResponse)
def get_menu(
    restaurant_id: str,
    veg_type: str | None = Query(default=None),
    jain_only: bool = Query(default=False),
    max_price: int | None = Query(default=None, ge=1),
    max_spice_level: int | None = Query(default=None, ge=0, le=5),
    search: str | None = Query(default=None),
    user_lat: float | None = Query(default=None),
    user_lng: float | None = Query(default=None),
    db: Session = Depends(get_db),
) -> RestaurantMenuResponse:
    """Retrieve a restaurant's menu with optional dish filters."""
    restaurant_out, dishes = get_restaurant_menu(
        db,
        restaurant_id,
        veg_type=veg_type,
        jain_only=jain_only,
        max_price=max_price,
        max_spice_level=max_spice_level,
        search=search,
        user_lat=user_lat,
        user_lng=user_lng,
    )
    return RestaurantMenuResponse(
        restaurant=restaurant_out,
        items=[DishOut.model_validate(d) for d in dishes],
    )
