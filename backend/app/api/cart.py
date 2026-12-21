from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.commerce import (
    CartItemAddRequest,
    CartItemUpdateRequest,
    CartOut,
)
from app.services.commerce_service import (
    _get_or_create_cart,
    add_item_to_cart,
    clear_user_cart,
    remove_cart_item,
    serialize_cart,
    update_cart_item_quantity,
)

router = APIRouter(prefix="/api/cart", tags=["Cart"])


@router.get("", response_model=CartOut)
def get_cart(
    user_lat: float | None = Query(default=None),
    user_lng: float | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    """Return the authenticated user's cart with backend-computed totals."""
    cart = _get_or_create_cart(db, current_user.id)
    return serialize_cart(cart, user_lat=user_lat, user_lng=user_lng)


@router.post("/items", response_model=CartOut)
def add_cart_item(
    payload: CartItemAddRequest,
    user_lat: float | None = Query(default=None),
    user_lng: float | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    """Add a dish to the authenticated user's cart after diet/allergen checks."""
    cart = add_item_to_cart(
        db,
        user=current_user,
        dish_id=payload.dish_id,
        quantity=payload.quantity,
        allow_over_budget=payload.allow_over_budget,
    )
    return serialize_cart(cart, user_lat=user_lat, user_lng=user_lng)


@router.put("/items/{item_id}", response_model=CartOut)
def update_cart_item(
    item_id: int,
    payload: CartItemUpdateRequest,
    user_lat: float | None = Query(default=None),
    user_lng: float | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    """Update quantity of an item in the authenticated user's cart."""
    cart = update_cart_item_quantity(
        db,
        user=current_user,
        item_id=item_id,
        quantity=payload.quantity,
        allow_over_budget=payload.allow_over_budget,
    )
    return serialize_cart(cart, user_lat=user_lat, user_lng=user_lng)


@router.delete("/items/{item_id}", response_model=CartOut)
def delete_cart_item(
    item_id: int,
    user_lat: float | None = Query(default=None),
    user_lng: float | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    """Remove an item from the authenticated user's cart."""
    cart = remove_cart_item(db, user=current_user, item_id=item_id)
    return serialize_cart(cart, user_lat=user_lat, user_lng=user_lng)


@router.delete("", response_model=CartOut)
def delete_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    """Clear all items from the authenticated user's cart."""
    cart = clear_user_cart(db, user=current_user)
    return serialize_cart(cart)
