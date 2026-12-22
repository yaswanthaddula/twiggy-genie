from datetime import datetime, timedelta, timezone
import math
import secrets
from fastapi import HTTPException, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, joinedload
from app.config import get_settings
from app.models.commerce import (
    CANCELLABLE_STATUSES,
    Cart,
    CartItem,
    Dish,
    ORDER_LIFECYCLE,
    Order,
    OrderConfirmation,
    OrderEvent,
    OrderItem,
    Restaurant,
    VALID_PAYMENT_METHODS,
)
from app.models.user import User
from app.schemas.commerce import (
    CartItemOut,
    CartOut,
    OrderCreateRequest,
    PaginatedRestaurantsResponse,
    RestaurantOut,
)
from app.services.safety_service import (
    resolve_effective_budget,
    validate_budget,
    validate_dish_safety,
)

DELIVERY_FEE_RUPEES = 35
TAX_RATE = 0.05


def compute_payable_totals(subtotal: int) -> tuple[int, int, int]:
    """Return (delivery_fee, taxes, total) consistently for cart, preview, and order."""
    if subtotal <= 0:
        return 0, 0, 0
    delivery_fee = DELIVERY_FEE_RUPEES
    taxes = int(round(subtotal * TAX_RATE))
    return delivery_fee, taxes, subtotal + delivery_fee + taxes


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _invalidate_cart_confirmations(db: Session, cart: Cart) -> None:
    """Increment cart version and invalidate any unused order confirmations."""
    now = datetime.now(timezone.utc)
    cart.version += 1
    db.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.cart_id == cart.id,
            OrderConfirmation.is_used.is_(False),
        )
        .values(is_used=True, used_at=now)
    )


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def compute_eta(
    *,
    restaurant: Restaurant,
    prep_minutes: int,
    user_lat: float | None,
    user_lng: float | None,
) -> tuple[int | None, bool, str]:
    """Calculate ETA from prep_minutes and Haversine travel time when coordinates exist."""
    if user_lat is None or user_lng is None:
        return (
            None,
            False,
            "Delivery ETA unavailable: user location coordinates not provided.",
        )

    distance_km = _haversine_km(restaurant.lat, restaurant.lng, user_lat, user_lng)
    travel_minutes = max(5, round(distance_km * 2.4) + 5)
    total_eta = max(1, prep_minutes + travel_minutes)
    return (
        total_eta,
        True,
        f"Estimated {total_eta} mins ({prep_minutes}m prep + {travel_minutes}m travel).",
    )


def _restaurant_to_out(
    db: Session,
    restaurant: Restaurant,
    user_lat: float | None,
    user_lng: float | None,
) -> RestaurantOut:
    avg_prep = db.scalar(
        select(func.avg(Dish.prep_minutes)).where(Dish.restaurant_id == restaurant.id)
    )
    prep_minutes = int(round(avg_prep)) if avg_prep is not None else 15
    eta_minutes, eta_available, eta_note = compute_eta(
        restaurant=restaurant,
        prep_minutes=prep_minutes,
        user_lat=user_lat,
        user_lng=user_lng,
    )
    return RestaurantOut(
        id=restaurant.id,
        name=restaurant.name,
        city=restaurant.city,
        cuisine=restaurant.cuisine,
        description=restaurant.description,
        lat=restaurant.lat,
        lng=restaurant.lng,
        rating=restaurant.rating,
        open_hours=restaurant.open_hours,
        is_open=restaurant.is_open,
        price_band=restaurant.price_band,
        estimated_minutes=eta_minutes,
        eta_available=eta_available,
        eta_note=eta_note,
    )


def list_restaurants(
    db: Session,
    *,
    city: str | None = None,
    cuisine: str | None = None,
    diet: str | None = None,
    veg_only: bool = False,
    jain_only: bool = False,
    min_price_band: int | None = None,
    max_price_band: int | None = None,
    min_price: int | None = None,
    max_price: int | None = None,
    min_rating: float | None = None,
    is_open: bool | None = None,
    max_eta_minutes: int | None = None,
    search: str | None = None,
    user_lat: float | None = None,
    user_lng: float | None = None,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedRestaurantsResponse:
    stmt = select(Restaurant)

    if city:
        stmt = stmt.where(func.lower(Restaurant.city) == city.strip().lower())
    if cuisine and cuisine.strip().lower() != "all":
        stmt = stmt.where(func.lower(Restaurant.cuisine) == cuisine.strip().lower())
    if min_price_band is not None:
        stmt = stmt.where(Restaurant.price_band >= min_price_band)
    if max_price_band is not None:
        stmt = stmt.where(Restaurant.price_band <= max_price_band)
    if min_rating is not None:
        stmt = stmt.where(Restaurant.rating >= min_rating)
    if is_open is not None:
        stmt = stmt.where(Restaurant.is_open.is_(is_open))

    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        dish_match = select(Dish.restaurant_id).where(
            func.lower(Dish.name).like(term)
        )
        stmt = stmt.where(
            or_(
                func.lower(Restaurant.name).like(term),
                func.lower(Restaurant.cuisine).like(term),
                func.lower(Restaurant.city).like(term),
                Restaurant.id.in_(dish_match),
            )
        )

    # Dish-level filters (diet, veg_only, jain_only, price range)
    dish_filters = []
    effective_diet = "veg" if veg_only else (diet.lower() if diet else None)
    if effective_diet == "veg":
        dish_filters.append(Dish.veg_type == "veg")
    elif effective_diet == "jain" or jain_only:
        dish_filters.append(Dish.veg_type == "veg")
        dish_filters.append(Dish.jain_friendly.is_(True))
    elif effective_diet in ("egg", "eggetarian"):
        dish_filters.append(Dish.veg_type.in_(["veg", "egg"]))

    if jain_only:
        dish_filters.append(Dish.veg_type == "veg")
        dish_filters.append(Dish.jain_friendly.is_(True))
    if min_price is not None:
        dish_filters.append(Dish.price >= min_price)
    if max_price is not None:
        dish_filters.append(Dish.price <= max_price)

    if dish_filters:
        matching_restaurants = select(Dish.restaurant_id).where(*dish_filters)
        stmt = stmt.where(Restaurant.id.in_(matching_restaurants))

    stmt = stmt.order_by(Restaurant.rating.desc(), Restaurant.id.asc())
    all_rows = list(db.scalars(stmt).all())

    out_rows = [
        _restaurant_to_out(db, r, user_lat, user_lng) for r in all_rows
    ]

    if max_eta_minutes is not None and user_lat is not None and user_lng is not None:
        out_rows = [
            r
            for r in out_rows
            if r.estimated_minutes is not None and r.estimated_minutes <= max_eta_minutes
        ]

    total = len(out_rows)
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    start = (page - 1) * page_size
    paginated_items = out_rows[start : start + page_size]

    return PaginatedRestaurantsResponse(
        items=paginated_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def get_restaurant_or_404(db: Session, restaurant_id: str) -> Restaurant:
    restaurant = db.scalar(select(Restaurant).where(Restaurant.id == restaurant_id))
    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found.",
        )
    return restaurant


def get_restaurant_menu(
    db: Session,
    restaurant_id: str,
    *,
    veg_type: str | None = None,
    jain_only: bool = False,
    max_price: int | None = None,
    max_spice_level: int | None = None,
    search: str | None = None,
    user_lat: float | None = None,
    user_lng: float | None = None,
):
    restaurant = get_restaurant_or_404(db, restaurant_id)
    stmt = select(Dish).where(Dish.restaurant_id == restaurant_id)

    if veg_type:
        stmt = stmt.where(Dish.veg_type == veg_type.lower())
    if jain_only:
        stmt = stmt.where(Dish.veg_type == "veg", Dish.jain_friendly.is_(True))
    if max_price is not None:
        stmt = stmt.where(Dish.price <= max_price)
    if max_spice_level is not None:
        stmt = stmt.where(Dish.spice_level <= max_spice_level)
    if search and search.strip():
        stmt = stmt.where(func.lower(Dish.name).like(f"%{search.strip().lower()}%"))

    stmt = stmt.order_by(Dish.id.asc())
    dishes = list(db.scalars(stmt).all())
    restaurant_out = _restaurant_to_out(db, restaurant, user_lat, user_lng)
    return restaurant_out, dishes


def _get_or_create_cart(db: Session, user_id: int) -> Cart:
    cart = db.scalar(
        select(Cart)
        .options(
            joinedload(Cart.items).joinedload(CartItem.dish),
            joinedload(Cart.restaurant),
        )
        .where(Cart.user_id == user_id)
    )
    if cart is None:
        cart = Cart(user_id=user_id, restaurant_id=None)
        db.add(cart)
        db.commit()
        cart = db.scalar(
            select(Cart)
            .options(
                joinedload(Cart.items).joinedload(CartItem.dish),
                joinedload(Cart.restaurant),
            )
            .where(Cart.user_id == user_id)
        )
    return cart


def serialize_cart(
    cart: Cart,
    *,
    user_lat: float | None = None,
    user_lng: float | None = None,
) -> CartOut:
    items_out: list[CartItemOut] = []
    subtotal = 0
    max_prep = 0

    for item in cart.items:
        dish = item.dish
        line_total = dish.price * item.quantity
        subtotal += line_total
        max_prep = max(max_prep, dish.prep_minutes)
        items_out.append(
            CartItemOut(
                id=item.id,
                dish_id=dish.id,
                dish_name=dish.name,
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                unit_price=dish.price,
                quantity=item.quantity,
                line_total=line_total,
                is_available=dish.is_available,
            )
        )

    delivery_fee, taxes, total = compute_payable_totals(subtotal)

    if cart.restaurant and items_out:
        eta_min, eta_avail, eta_note = compute_eta(
            restaurant=cart.restaurant,
            prep_minutes=max_prep,
            user_lat=user_lat,
            user_lng=user_lng,
        )
    else:
        eta_min, eta_avail, eta_note = (
            None,
            False,
            "Delivery ETA unavailable: cart is empty or location coordinates not provided.",
        )

    return CartOut(
        id=cart.id,
        restaurant_id=cart.restaurant_id,
        restaurant_name=cart.restaurant.name if cart.restaurant else None,
        items=items_out,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        taxes=taxes,
        total=total,
        estimated_minutes=eta_min,
        eta_available=eta_avail,
        eta_note=eta_note,
    )


def add_item_to_cart(
    db: Session,
    *,
    user: User,
    dish_id: str,
    quantity: int,
    max_budget: int | None = None,
    allow_over_budget: bool = False,
) -> Cart:
    dish = db.scalar(
        select(Dish).options(joinedload(Dish.restaurant)).where(Dish.id == dish_id)
    )
    if dish is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dish '{dish_id}' not found.",
        )

    if not dish.restaurant.is_open:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Restaurant '{dish.restaurant.name}' is currently closed.",
        )

    validate_dish_safety(dish, user.profile)

    cart = _get_or_create_cart(db, user.id)
    if cart.items and cart.restaurant_id and cart.restaurant_id != dish.restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Your cart contains items from another restaurant. "
                "Clear your cart before adding dishes from a different restaurant."
            ),
        )

    current_subtotal = sum(i.dish.price * i.quantity for i in cart.items)
    projected_subtotal = current_subtotal + (dish.price * quantity)
    _, _, projected_total = compute_payable_totals(projected_subtotal)
    effective_budget = resolve_effective_budget(
        user.profile.default_budget if user.profile else None, max_budget
    )
    validate_budget(
        projected_total, effective_budget, allow_over_budget=allow_over_budget
    )

    cart.restaurant_id = dish.restaurant_id
    existing_item = next((i for i in cart.items if i.dish_id == dish.id), None)
    if existing_item is not None:
        new_qty = existing_item.quantity + quantity
        if new_qty > 20:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Maximum quantity per dish is 20.",
            )
        existing_item.quantity = new_qty
    else:
        db.add(CartItem(cart_id=cart.id, dish_id=dish.id, quantity=quantity))

    _invalidate_cart_confirmations(db, cart)
    db.commit()
    db.expire_all()
    return _get_or_create_cart(db, user.id)


def update_cart_item_quantity(
    db: Session,
    *,
    user: User,
    item_id: int,
    quantity: int,
    max_budget: int | None = None,
    allow_over_budget: bool = False,
) -> Cart:
    cart = _get_or_create_cart(db, user.id)
    item = next((i for i in cart.items if i.id == item_id), None)
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cart item not found.",
        )

    validate_dish_safety(item.dish, user.profile)
    projected_subtotal = sum(
        (item.dish.price * quantity if i.id == item.id else i.dish.price * i.quantity)
        for i in cart.items
    )
    _, _, projected_total = compute_payable_totals(projected_subtotal)
    effective_budget = resolve_effective_budget(
        user.profile.default_budget if user.profile else None, max_budget
    )
    validate_budget(
        projected_total, effective_budget, allow_over_budget=allow_over_budget
    )

    item.quantity = quantity
    _invalidate_cart_confirmations(db, cart)
    db.commit()
    db.expire_all()
    return _get_or_create_cart(db, user.id)


def remove_cart_item(db: Session, *, user: User, item_id: int) -> Cart:
    cart = _get_or_create_cart(db, user.id)
    item = next((i for i in cart.items if i.id == item_id), None)
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cart item not found.",
        )

    db.delete(item)
    db.flush()
    remaining = db.scalar(
        select(func.count(CartItem.id)).where(CartItem.cart_id == cart.id)
    )
    if remaining == 0:
        cart.restaurant_id = None
    _invalidate_cart_confirmations(db, cart)
    db.commit()
    db.expire_all()
    return _get_or_create_cart(db, user.id)


def clear_user_cart(db: Session, *, user: User) -> Cart:
    cart = _get_or_create_cart(db, user.id)
    for item in list(cart.items):
        db.delete(item)
    cart.items.clear()
    cart.restaurant_id = None
    _invalidate_cart_confirmations(db, cart)
    db.commit()
    db.expire_all()
    return _get_or_create_cart(db, user.id)


def _resolve_and_validate_checkout_details(
    *,
    user: User,
    delivery_address: str | None,
    delivery_city: str | None,
    delivery_phone: str | None,
    payment_method: str,
    save_address: bool = False,
    require_address: bool = False,
) -> tuple[str | None, str, str | None, str]:
    """Validate simulated payment method and resolve delivery address/city/phone."""
    normalized_payment = (payment_method or "COD_SIMULATED").strip().upper()
    if normalized_payment not in VALID_PAYMENT_METHODS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Invalid payment method. Choose 'COD_SIMULATED' or 'UPI_SIMULATED'."
            ),
        )

    if delivery_address is not None:
        resolved_address = delivery_address.strip()
        if not resolved_address:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Delivery address cannot be empty.",
            )
    else:
        resolved_address = (
            user.profile.address.strip()
            if user.profile and user.profile.address
            else None
        )

    if require_address and not resolved_address:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please select or enter a delivery address before placing your order.",
        )

    resolved_city = (
        delivery_city.strip()
        if delivery_city is not None
        else (user.profile.city.strip() if user.profile and user.profile.city else "")
    )
    resolved_phone = (
        delivery_phone.strip() or None
        if delivery_phone is not None
        else (
            user.profile.phone.strip()
            if user.profile and user.profile.phone
            else None
        )
    )

    if save_address and user.profile is not None:
        if resolved_address:
            user.profile.address = resolved_address
        if delivery_city is not None:
            user.profile.city = resolved_city
        if delivery_phone is not None:
            user.profile.phone = resolved_phone

    return resolved_address, resolved_city, resolved_phone, normalized_payment


def create_order_from_cart(
    db: Session, *, user: User, payload: OrderCreateRequest
) -> Order:
    cart = _get_or_create_cart(db, user.id)
    if not cart.items or not cart.restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your cart is empty.",
        )

    restaurant = get_restaurant_or_404(db, cart.restaurant_id)
    if not restaurant.is_open:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Restaurant '{restaurant.name}' is currently closed.",
        )

    subtotal = 0
    max_prep = 0
    order_items: list[OrderItem] = []

    for item in cart.items:
        dish = item.dish
        validate_dish_safety(dish, user.profile)
        line_total = dish.price * item.quantity
        subtotal += line_total
        max_prep = max(max_prep, dish.prep_minutes)
        order_items.append(
            OrderItem(
                dish_id=dish.id,
                dish_name=dish.name,
                unit_price=dish.price,
                quantity=item.quantity,
                line_total=line_total,
            )
        )

    delivery_fee, taxes, total = compute_payable_totals(subtotal)
    effective_budget = resolve_effective_budget(
        user.profile.default_budget if user.profile else None, None
    )
    validate_budget(
        total, effective_budget, allow_over_budget=payload.allow_over_budget
    )

    eta_min, _, _ = compute_eta(
        restaurant=restaurant,
        prep_minutes=max_prep,
        user_lat=payload.user_lat,
        user_lng=payload.user_lng,
    )

    delivery_address, delivery_city, delivery_phone, payment_method = (
        _resolve_and_validate_checkout_details(
            user=user,
            delivery_address=payload.delivery_address,
            delivery_city=payload.delivery_city,
            delivery_phone=payload.delivery_phone,
            payment_method=payload.payment_method,
            save_address=payload.save_address,
            require_address=payload.require_address,
        )
    )

    order = Order(
        user_id=user.id,
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        status="PLACED",
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        taxes=taxes,
        total=total,
        delivery_address=delivery_address,
        delivery_city=delivery_city,
        delivery_phone=delivery_phone,
        payment_method=payment_method,
        payment_status="SIMULATED",
        estimated_minutes=eta_min,
    )
    order.items = order_items
    order.events = [
        OrderEvent(status="PLACED", note="Order placed from validated cart.")
    ]
    db.add(order)

    for item in list(cart.items):
        db.delete(item)
    cart.items.clear()
    cart.restaurant_id = None

    db.commit()
    db.expire_all()
    return get_user_order_or_404(db, user_id=user.id, order_id=order.id)


def list_user_orders(db: Session, *, user_id: int) -> list[Order]:
    stmt = (
        select(Order)
        .options(joinedload(Order.items), joinedload(Order.events))
        .where(Order.user_id == user_id)
        .order_by(Order.created_at.desc(), Order.id.desc())
    )
    return list(db.scalars(stmt).unique().all())


def get_user_order_or_404(db: Session, *, user_id: int, order_id: int) -> Order:
    order = db.scalar(
        select(Order)
        .options(joinedload(Order.items), joinedload(Order.events))
        .where(Order.id == order_id, Order.user_id == user_id)
    )
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found.",
        )
    return order


def cancel_user_order(db: Session, *, user_id: int, order_id: int) -> Order:
    order = get_user_order_or_404(db, user_id=user_id, order_id=order_id)
    if order.status not in CANCELLABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Order cannot be cancelled in status '{order.status}'. "
                f"Cancellation is only permitted in: {', '.join(CANCELLABLE_STATUSES)}."
            ),
        )

    order.status = "CANCELLED"
    db.add(
        OrderEvent(
            order_id=order.id,
            status="CANCELLED",
            note="Order cancelled by customer.",
        )
    )
    db.commit()
    db.expire_all()
    return get_user_order_or_404(db, user_id=user_id, order_id=order_id)


def advance_simulated_order(db: Session, *, user_id: int, order_id: int) -> Order:
    order = get_user_order_or_404(db, user_id=user_id, order_id=order_id)
    if order.status == "CANCELLED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cancelled orders cannot be advanced.",
        )
    if order.status == "DELIVERED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Order is already delivered.",
        )

    idx = ORDER_LIFECYCLE.index(order.status)
    next_status = ORDER_LIFECYCLE[idx + 1]
    order.status = next_status
    db.add(
        OrderEvent(
            order_id=order.id,
            status=next_status,
            note=f"Simulated status transition to {next_status}.",
        )
    )
    db.commit()
    db.expire_all()
    return get_user_order_or_404(db, user_id=user_id, order_id=order_id)


def preview_order_from_cart(
    db: Session,
    *,
    user: User,
    user_lat: float | None = None,
    user_lng: float | None = None,
    max_budget: int | None = None,
    allow_over_budget: bool = False,
) -> tuple[OrderConfirmation, Restaurant, str]:
    """Validate cart and create a single-use, expiring OrderConfirmation."""
    cart = _get_or_create_cart(db, user.id)
    if not cart.items or not cart.restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your cart is empty.",
        )

    restaurant = get_restaurant_or_404(db, cart.restaurant_id)
    if not restaurant.is_open:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Restaurant '{restaurant.name}' is currently closed.",
        )

    subtotal = 0
    max_prep = 0
    snapshot: list[dict] = []
    for item in cart.items:
        dish = item.dish
        validate_dish_safety(dish, user.profile)
        line_total = dish.price * item.quantity
        subtotal += line_total
        max_prep = max(max_prep, dish.prep_minutes)
        snapshot.append(
            {
                "dish_id": dish.id,
                "dish_name": dish.name,
                "unit_price": dish.price,
                "quantity": item.quantity,
                "line_total": line_total,
            }
        )

    delivery_fee, taxes, total = compute_payable_totals(subtotal)
    effective_budget = resolve_effective_budget(
        user.profile.default_budget if user.profile else None, max_budget
    )
    validate_budget(total, effective_budget, allow_over_budget=allow_over_budget)
    eta_min, _, eta_note = compute_eta(
        restaurant=restaurant,
        prep_minutes=max_prep,
        user_lat=user_lat,
        user_lng=user_lng,
    )

    now = datetime.now(timezone.utc)
    # Invalidate any prior unused confirmations for this cart
    db.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.cart_id == cart.id,
            OrderConfirmation.is_used.is_(False),
        )
        .values(is_used=True, used_at=now)
    )

    ttl = get_settings().order_confirmation_ttl_seconds
    confirmation = OrderConfirmation(
        id=secrets.token_urlsafe(32),
        user_id=user.id,
        cart_id=cart.id,
        restaurant_id=restaurant.id,
        cart_version=cart.version,
        items_snapshot=snapshot,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        taxes=taxes,
        total=total,
        estimated_minutes=eta_min,
        is_used=False,
        expires_at=now + timedelta(seconds=ttl),
    )
    db.add(confirmation)
    db.commit()
    db.refresh(confirmation)
    return confirmation, restaurant, eta_note


def place_confirmed_order(
    db: Session,
    *,
    user: User,
    confirmation_id: str,
    delivery_address: str | None = None,
    delivery_city: str | None = None,
    delivery_phone: str | None = None,
    payment_method: str = "COD_SIMULATED",
    user_lat: float | None = None,
    user_lng: float | None = None,
    max_budget: int | None = None,
    allow_over_budget: bool = False,
) -> Order:
    """Atomically validate confirmation_id and create an Order."""
    if not confirmation_id or not confirmation_id.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A valid confirmation_id from preview_order is required.",
        )

    conf = db.scalar(
        select(OrderConfirmation).where(
            OrderConfirmation.id == confirmation_id.strip()
        )
    )
    if conf is None or conf.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order confirmation not found.",
        )

    if conf.is_used:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Order confirmation has already been used or invalidated.",
        )

    now = datetime.now(timezone.utc)
    if _as_utc(conf.expires_at) <= now:
        conf.is_used = True
        conf.used_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Order confirmation has expired. Please call preview_order again.",
        )

    cart = _get_or_create_cart(db, user.id)
    if (
        not cart.items
        or cart.id != conf.cart_id
        or cart.version != conf.cart_version
        or cart.restaurant_id != conf.restaurant_id
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cart has changed since preview_order. Please preview your order again.",
        )

    restaurant = get_restaurant_or_404(db, cart.restaurant_id)
    if not restaurant.is_open:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Restaurant '{restaurant.name}' is currently closed.",
        )

    subtotal = 0
    max_prep = 0
    order_items: list[OrderItem] = []
    for item in cart.items:
        dish = item.dish
        validate_dish_safety(dish, user.profile)
        line_total = dish.price * item.quantity
        subtotal += line_total
        max_prep = max(max_prep, dish.prep_minutes)
        order_items.append(
            OrderItem(
                dish_id=dish.id,
                dish_name=dish.name,
                unit_price=dish.price,
                quantity=item.quantity,
                line_total=line_total,
            )
        )

    delivery_fee, taxes, total = compute_payable_totals(subtotal)
    effective_budget = resolve_effective_budget(
        user.profile.default_budget if user.profile else None, max_budget
    )
    validate_budget(total, effective_budget, allow_over_budget=allow_over_budget)

    # Atomic single-use claim on confirmation row
    claim_result = db.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.id == conf.id,
            OrderConfirmation.user_id == user.id,
            OrderConfirmation.is_used.is_(False),
        )
        .values(is_used=True, used_at=now)
    )
    if claim_result.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Order confirmation has already been used.",
        )

    eta_min = conf.estimated_minutes
    if user_lat is not None and user_lng is not None:
        eta_min, _, _ = compute_eta(
            restaurant=restaurant,
            prep_minutes=max_prep,
            user_lat=user_lat,
            user_lng=user_lng,
        )

    resolved_address, resolved_city, resolved_phone, resolved_payment = (
        _resolve_and_validate_checkout_details(
            user=user,
            delivery_address=delivery_address,
            delivery_city=delivery_city,
            delivery_phone=delivery_phone,
            payment_method=payment_method,
        )
    )

    order = Order(
        user_id=user.id,
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        status="PLACED",
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        taxes=taxes,
        total=total,
        delivery_address=resolved_address,
        delivery_city=resolved_city,
        delivery_phone=resolved_phone,
        payment_method=resolved_payment,
        payment_status="SIMULATED",
        estimated_minutes=eta_min,
    )
    order.items = order_items
    order.events = [
        OrderEvent(status="PLACED", note="Order placed via confirmed preview.")
    ]
    db.add(order)

    for item in list(cart.items):
        db.delete(item)
    cart.items.clear()
    cart.restaurant_id = None
    cart.version += 1

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.expire_all()
    return get_user_order_or_404(db, user_id=user.id, order_id=order.id)
