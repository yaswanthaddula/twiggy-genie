from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.commerce import OrderCreateRequest, OrderOut
from app.services.commerce_service import (
    advance_simulated_order,
    cancel_user_order,
    create_order_from_cart,
    get_user_order_or_404,
    list_user_orders,
)

router = APIRouter(prefix="/api/orders", tags=["Orders"])


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def place_order(
    payload: OrderCreateRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    """Create a simulated order from the authenticated user's validated cart."""
    order = create_order_from_cart(
        db, user=current_user, payload=payload or OrderCreateRequest()
    )
    return OrderOut.model_validate(order)


@router.get("", response_model=list[OrderOut])
def get_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OrderOut]:
    """List all orders belonging to the authenticated user."""
    orders = list_user_orders(db, user_id=current_user.id)
    return [OrderOut.model_validate(o) for o in orders]


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    """Retrieve a single order owned by the authenticated user."""
    order = get_user_order_or_404(db, user_id=current_user.id, order_id=order_id)
    return OrderOut.model_validate(order)


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    """Cancel an order if it is still in a cancellable state."""
    order = cancel_user_order(db, user_id=current_user.id, order_id=order_id)
    return OrderOut.model_validate(order)


@router.post("/{order_id}/advance", response_model=OrderOut)
def advance_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    """Controlled simulator endpoint to advance an order to the next status."""
    order = advance_simulated_order(db, user_id=current_user.id, order_id=order_id)
    return OrderOut.model_validate(order)
