from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
from typing import Callable
from fastapi import HTTPException
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from starlette.responses import JSONResponse
from app.auth.security import decode_access_token
from app.database import SessionLocal
from app.models.commerce import Dish
from app.models.user import User
from app.schemas.commerce import (
    CartItemOut,
    DishOut,
    OrderEventOut,
    OrderItemOut,
    RestaurantOut,
)
from app.services.commerce_service import (
    _get_or_create_cart,
    add_item_to_cart,
    cancel_user_order,
    get_restaurant_menu,
    get_user_order_or_404,
    list_restaurants,
    place_confirmed_order,
    preview_order_from_cart,
    serialize_cart,
)

# Overridable session provider for testing
_db_session_provider: ContextVar[Callable[[], Session] | None] = ContextVar(
    "_db_session_provider", default=None
)
_current_mcp_user_id: ContextVar[int | None] = ContextVar(
    "_current_mcp_user_id", default=None
)

# Hook set by app.main if FastAPI dependency_overrides[get_db] is active
_override_get_db_callable: Callable | None = None


def set_db_override_resolver(resolver: Callable | None) -> None:
    """Register a callable that returns an overridden DB generator (for tests)."""
    global _override_get_db_callable
    _override_get_db_callable = resolver


@contextmanager
def _mcp_db():
    """Yield a SQLAlchemy Session for MCP requests, respecting test overrides."""
    if _override_get_db_callable is not None:
        override = _override_get_db_callable()
        if override is not None:
            gen = override()
            db = next(gen)
            try:
                yield db
            finally:
                try:
                    next(gen)
                except StopIteration:
                    pass
            return

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _load_authenticated_user(db: Session) -> User:
    user_id = _current_mcp_user_id.get()
    if user_id is None:
        raise ToolError("Not authenticated.")

    user = db.scalar(
        select(User).options(joinedload(User.profile)).where(User.id == user_id)
    )
    if user is None or not user.is_active:
        raise ToolError("Authenticated user not found or inactive.")
    if not user.is_eval and not user.is_verified:
        raise ToolError("Email not verified.")
    return user


# --- Typed MCP Output Schemas ---


class SearchRestaurantsOutput(BaseModel):
    items: list[RestaurantOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class GetMenuOutput(BaseModel):
    restaurant: RestaurantOut
    items: list[DishOut]


class DietaryProfileSummary(BaseModel):
    diet_preference: str
    allergens: list[str]
    validated: bool = True


class CartSummaryOutput(BaseModel):
    id: int | None
    restaurant_id: str | None
    restaurant_name: str | None
    items: list[CartItemOut]
    subtotal: int
    delivery_fee: int
    taxes: int
    total: int
    estimated_minutes: int | None
    eta_available: bool
    eta_note: str
    dietary_profile: DietaryProfileSummary


class PreviewItemSnapshot(BaseModel):
    dish_id: str
    dish_name: str
    unit_price: int
    quantity: int
    line_total: int


class PreviewOrderOutput(BaseModel):
    confirmation_id: str
    expires_at: datetime
    restaurant_id: str
    restaurant_name: str
    items: list[PreviewItemSnapshot]
    subtotal: int
    delivery_fee: int
    taxes: int
    total: int
    estimated_minutes: int | None
    eta_note: str


class PlaceOrderOutput(BaseModel):
    order_id: int
    status: str
    restaurant_id: str
    restaurant_name: str
    items: list[OrderItemOut]
    subtotal: int
    delivery_fee: int
    taxes: int
    total: int
    estimated_minutes: int | None
    events: list[OrderEventOut]


class TrackOrderOutput(BaseModel):
    order_id: int
    status: str
    restaurant_id: str
    restaurant_name: str
    items: list[OrderItemOut]
    total: int
    status_history: list[OrderEventOut]
    latest_event: OrderEventOut | None


class CancelOrderOutput(BaseModel):
    order_id: int
    status: str
    restaurant_id: str
    restaurant_name: str
    total: int
    latest_event: OrderEventOut | None


# --- Official MCP Server Instance ---

mcp_server = MCPServer(
    name="Twiggy Genie MCP Server",
    instructions=(
        "Twiggy Genie Commerce MCP Server. All tools operate under the "
        "authenticated user's Bearer token. Order placement requires a valid "
        "confirmation_id obtained from preview_order."
    ),
)


@mcp_server.tool(
    name="search_restaurants",
    description=(
        "Search and filter restaurants from the Twiggy catalog by city, "
        "cuisine, vegetarian/Jain preference, maximum price, rating, ETA, and keywords."
    ),
    structured_output=True,
)
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    veg_only: bool = False,
    jain_only: bool = False,
    max_price: int | None = Field(default=None, ge=1),
    min_rating: float | None = Field(default=None, ge=0.0, le=5.0),
    max_eta_minutes: int | None = Field(default=None, ge=1),
    search: str | None = None,
    user_lat: float | None = None,
    user_lng: float | None = None,
    page: int = Field(default=1, ge=1),
    page_size: int = Field(default=20, ge=1, le=100),
) -> SearchRestaurantsOutput:
    with _mcp_db() as db:
        _load_authenticated_user(db)
        res = list_restaurants(
            db,
            city=city,
            cuisine=cuisine,
            veg_only=veg_only,
            jain_only=jain_only,
            max_price=max_price,
            min_rating=min_rating,
            max_eta_minutes=max_eta_minutes,
            search=search,
            user_lat=user_lat,
            user_lng=user_lng,
            page=page,
            page_size=page_size,
        )
        return SearchRestaurantsOutput(
            items=res.items,
            total=res.total,
            page=res.page,
            page_size=res.page_size,
            total_pages=res.total_pages,
        )


@mcp_server.tool(
    name="get_menu",
    description=(
        "Retrieve a restaurant's menu with prices, dietary classifications, "
        "spice levels, and allergen metadata."
    ),
    structured_output=True,
)
def get_menu(
    restaurant_id: str,
    veg_type: str | None = None,
    jain_only: bool = False,
    max_price: int | None = Field(default=None, ge=1),
    max_spice_level: int | None = Field(default=None, ge=0, le=5),
    search: str | None = None,
    user_lat: float | None = None,
    user_lng: float | None = None,
) -> GetMenuOutput:
    with _mcp_db() as db:
        _load_authenticated_user(db)
        try:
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
        except HTTPException as exc:
            raise ToolError(exc.detail) from exc

        return GetMenuOutput(
            restaurant=restaurant_out,
            items=[DishOut.model_validate(d) for d in dishes],
        )


def _cart_to_summary(cart, user: User, user_lat=None, user_lng=None) -> CartSummaryOutput:
    serialized = serialize_cart(cart, user_lat=user_lat, user_lng=user_lng)
    profile = user.profile
    return CartSummaryOutput(
        id=serialized.id,
        restaurant_id=serialized.restaurant_id,
        restaurant_name=serialized.restaurant_name,
        items=serialized.items,
        subtotal=serialized.subtotal,
        delivery_fee=serialized.delivery_fee,
        taxes=serialized.taxes,
        total=serialized.total,
        estimated_minutes=serialized.estimated_minutes,
        eta_available=serialized.eta_available,
        eta_note=serialized.eta_note,
        dietary_profile=DietaryProfileSummary(
            diet_preference=profile.diet_preference if profile else "veg",
            allergens=list(profile.allergens) if profile and profile.allergens else [],
            validated=True,
        ),
    )


@mcp_server.tool(
    name="add_to_cart",
    description=(
        "Add a dish to the authenticated user's cart after validating restaurant "
        "availability, dish availability, quantity limits, and user diet/allergen safety."
    ),
    structured_output=True,
)
def add_to_cart(
    restaurant_id: str,
    dish_id: str,
    quantity: int = Field(default=1, ge=1, le=20),
    user_lat: float | None = None,
    user_lng: float | None = None,
    max_budget: int | None = Field(default=None, ge=1),
    allow_over_budget: bool = False,
) -> CartSummaryOutput:
    with _mcp_db() as db:
        user = _load_authenticated_user(db)
        dish = db.scalar(select(Dish).where(Dish.id == dish_id))
        if dish is None:
            raise ToolError(f"Dish '{dish_id}' not found.")
        if dish.restaurant_id != restaurant_id:
            raise ToolError(
                f"Dish '{dish_id}' does not belong to restaurant '{restaurant_id}'."
            )
        try:
            cart = add_item_to_cart(
                db,
                user=user,
                dish_id=dish_id,
                quantity=quantity,
                max_budget=max_budget,
                allow_over_budget=allow_over_budget,
            )
        except HTTPException as exc:
            raise ToolError(exc.detail) from exc
        return _cart_to_summary(cart, user, user_lat=user_lat, user_lng=user_lng)


@mcp_server.tool(
    name="view_cart",
    description=(
        "View the authenticated user's current shopping cart, totals, ETA, and "
        "active dietary/allergen profile."
    ),
    structured_output=True,
)
def view_cart(
    user_lat: float | None = None,
    user_lng: float | None = None,
) -> CartSummaryOutput:
    with _mcp_db() as db:
        user = _load_authenticated_user(db)
        cart = _get_or_create_cart(db, user.id)
        return _cart_to_summary(cart, user, user_lat=user_lat, user_lng=user_lng)


@mcp_server.tool(
    name="preview_order",
    description=(
        "Preview the authenticated user's current cart and generate a single-use, "
        "expiring confirmation_id required before calling place_order."
    ),
    structured_output=True,
)
def preview_order(
    user_lat: float | None = None,
    user_lng: float | None = None,
    max_budget: int | None = Field(default=None, ge=1),
    allow_over_budget: bool = False,
) -> PreviewOrderOutput:
    with _mcp_db() as db:
        user = _load_authenticated_user(db)
        try:
            conf, restaurant, eta_note = preview_order_from_cart(
                db,
                user=user,
                user_lat=user_lat,
                user_lng=user_lng,
                max_budget=max_budget,
                allow_over_budget=allow_over_budget,
            )
        except HTTPException as exc:
            raise ToolError(exc.detail) from exc

        return PreviewOrderOutput(
            confirmation_id=conf.id,
            expires_at=conf.expires_at,
            restaurant_id=restaurant.id,
            restaurant_name=restaurant.name,
            items=[PreviewItemSnapshot.model_validate(i) for i in conf.items_snapshot],
            subtotal=conf.subtotal,
            delivery_fee=conf.delivery_fee,
            taxes=conf.taxes,
            total=conf.total,
            estimated_minutes=conf.estimated_minutes,
            eta_note=eta_note,
        )


@mcp_server.tool(
    name="place_order",
    description=(
        "Place an order using a valid, unexpired, unused confirmation_id from "
        "preview_order. Rejects direct order placement or modified carts."
    ),
    structured_output=True,
)
def place_order(
    confirmation_id: str,
    delivery_address: str | None = None,
    delivery_city: str | None = None,
    user_lat: float | None = None,
    user_lng: float | None = None,
    max_budget: int | None = Field(default=None, ge=1),
    allow_over_budget: bool = False,
) -> PlaceOrderOutput:
    with _mcp_db() as db:
        user = _load_authenticated_user(db)
        try:
            order = place_confirmed_order(
                db,
                user=user,
                confirmation_id=confirmation_id,
                delivery_address=delivery_address,
                delivery_city=delivery_city,
                user_lat=user_lat,
                user_lng=user_lng,
                max_budget=max_budget,
                allow_over_budget=allow_over_budget,
            )
        except HTTPException as exc:
            raise ToolError(exc.detail) from exc

        return PlaceOrderOutput(
            order_id=order.id,
            status=order.status,
            restaurant_id=order.restaurant_id,
            restaurant_name=order.restaurant_name,
            items=[OrderItemOut.model_validate(i) for i in order.items],
            subtotal=order.subtotal,
            delivery_fee=order.delivery_fee,
            taxes=order.taxes,
            total=order.total,
            estimated_minutes=order.estimated_minutes,
            events=[OrderEventOut.model_validate(e) for e in order.events],
        )


@mcp_server.tool(
    name="track_order",
    description=(
        "Track an order owned by the authenticated user, returning its status, "
        "items, total, status history, and latest simulator event."
    ),
    structured_output=True,
)
def track_order(order_id: int) -> TrackOrderOutput:
    with _mcp_db() as db:
        user = _load_authenticated_user(db)
        try:
            order = get_user_order_or_404(db, user_id=user.id, order_id=order_id)
        except HTTPException as exc:
            raise ToolError(exc.detail) from exc

        events = [OrderEventOut.model_validate(e) for e in order.events]
        return TrackOrderOutput(
            order_id=order.id,
            status=order.status,
            restaurant_id=order.restaurant_id,
            restaurant_name=order.restaurant_name,
            items=[OrderItemOut.model_validate(i) for i in order.items],
            total=order.total,
            status_history=events,
            latest_event=events[-1] if events else None,
        )


@mcp_server.tool(
    name="cancel_order",
    description=(
        "Cancel an order owned by the authenticated user if it is still in a "
        "cancellable state (PLACED or ACCEPTED)."
    ),
    structured_output=True,
)
def cancel_order(order_id: int) -> CancelOrderOutput:
    with _mcp_db() as db:
        user = _load_authenticated_user(db)
        try:
            order = cancel_user_order(db, user_id=user.id, order_id=order_id)
        except HTTPException as exc:
            raise ToolError(exc.detail) from exc

        events = [OrderEventOut.model_validate(e) for e in order.events]
        return CancelOrderOutput(
            order_id=order.id,
            status=order.status,
            restaurant_id=order.restaurant_id,
            restaurant_name=order.restaurant_name,
            total=order.total,
            latest_event=events[-1] if events else None,
        )


class MCPBearerAuthMiddleware:
    """ASGI middleware enforcing Bearer JWT auth on the /mcp endpoint."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if path != "/mcp" and not path.startswith("/mcp/"):
            await self.app(scope, receive, send)
            return

        headers = {
            k.decode("latin-1").lower(): v.decode("latin-1")
            for k, v in scope.get("headers", [])
        }
        auth_header = headers.get("authorization", "")
        if not auth_header.lower().startswith("bearer "):
            resp = JSONResponse(
                {"detail": "Not authenticated."},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await resp(scope, receive, send)
            return

        token = auth_header.split(" ", 1)[1].strip()
        try:
            payload = decode_access_token(token)
            user_id = int(payload["sub"])
        except HTTPException as exc:
            resp = JSONResponse(
                {"detail": exc.detail},
                status_code=exc.status_code,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await resp(scope, receive, send)
            return
        except (ValueError, TypeError):
            resp = JSONResponse(
                {"detail": "Invalid token subject."},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await resp(scope, receive, send)
            return

        with _mcp_db() as db:
            user = db.scalar(select(User).where(User.id == user_id))
            if user is None or not user.is_active:
                resp = JSONResponse(
                    {"detail": "User not found or inactive."},
                    status_code=401,
                    headers={"WWW-Authenticate": "Bearer"},
                )
                await resp(scope, receive, send)
                return
            if not user.is_eval and not user.is_verified:
                resp = JSONResponse(
                    {"detail": "Email not verified."},
                    status_code=403,
                )
                await resp(scope, receive, send)
                return
            if payload.get("ver", 0) != user.token_version:
                resp = JSONResponse(
                    {"detail": "Session has been invalidated."},
                    status_code=401,
                    headers={"WWW-Authenticate": "Bearer"},
                )
                await resp(scope, receive, send)
                return

        token_ctx = _current_mcp_user_id.set(user_id)
        try:
            await self.app(scope, receive, send)
        finally:
            _current_mcp_user_id.reset(token_ctx)


def create_mcp_asgi_app():
    """Return the Streamable HTTP Starlette app wrapped with Bearer auth."""
    starlette_app = mcp_server.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=False
        ),
    )
    return MCPBearerAuthMiddleware(starlette_app)
