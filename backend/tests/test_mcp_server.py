from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
import json
import anyio
import httpx2
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client
from sqlalchemy import select
from app.auth.security import create_access_token
from app.database import get_db
from app.main import create_app
from app.mcp import mcp_server, set_db_override_resolver
from app.models.commerce import Order, OrderConfirmation, Restaurant
from tests.test_commerce import _seed_sample_catalog


def _eval_token(client, *, diet="nonveg", allergens=None, city="Bengaluru", budget=1000):
    resp = client.post(
        "/api/eval/token",
        json={
            "diet": diet,
            "allergens": allergens or [],
            "city": city,
            "budget": budget,
        },
    )
    assert resp.status_code == 200
    return resp.json()["token"]


@asynccontextmanager
async def _mcp_session(db_session, token: str):
    mcp_app = create_app()

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    mcp_app.dependency_overrides[get_db] = override_get_db
    set_db_override_resolver(lambda: mcp_app.dependency_overrides.get(get_db))

    headers = {"Authorization": f"Bearer {token}"}
    async with mcp_server.session_manager.run():
        transport = httpx2.ASGITransport(app=mcp_app)
        async with httpx2.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8000", headers=headers
        ) as http_client:
            async with streamable_http_client(
                "http://127.0.0.1:8000/mcp", http_client=http_client
            ) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    yield session


def _run_async(coro):
    return anyio.run(lambda: coro)


def _parse_tool_json(result) -> dict:
    assert not result.is_error, f"Unexpected tool error: {result.content}"
    if getattr(result, "structured_content", None) is not None:
        return result.structured_content
    return json.loads(result.content[0].text)


def test_mcp_auth_rejects_missing_invalid_and_expired_tokens(client):
    # Missing token
    no_auth = client.post("/mcp", json={})
    assert no_auth.status_code == 401

    # Invalid token
    bad_auth = client.post(
        "/mcp",
        headers={"Authorization": "Bearer invalid.jwt.token"},
        json={},
    )
    assert bad_auth.status_code == 401

    # Expired token
    expired_token = create_access_token(
        user_id=999999,
        email="expired@example.com",
        expires_delta=timedelta(seconds=-10),
    )
    exp_auth = client.post(
        "/mcp",
        headers={"Authorization": f"Bearer {expired_token}"},
        json={},
    )
    assert exp_auth.status_code == 401


def test_mcp_tool_discovery_and_eval_token(client, db_session):
    _seed_sample_catalog(db_session)
    token = _eval_token(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)

    async def run():
        async with _mcp_session(db_session, token) as session:
            tools_res = await session.list_tools()
            names = {t.name for t in tools_res.tools}
            assert names == {
                "search_restaurants",
                "get_menu",
                "add_to_cart",
                "view_cart",
                "preview_order",
                "place_order",
                "track_order",
                "cancel_order",
            }
            for t in tools_res.tools:
                assert t.description
                assert t.input_schema

            # Search restaurants using eval token
            search_res = await session.call_tool(
                "search_restaurants", {"city": "Bengaluru", "veg_only": True}
            )
            data = _parse_tool_json(search_res)
            assert data["total"] >= 1

            # Get menu
            menu_res = await session.call_tool("get_menu", {"restaurant_id": "R001"})
            menu_data = _parse_tool_json(menu_res)
            assert menu_data["restaurant"]["id"] == "R001"
            assert len(menu_data["items"]) > 0

    _run_async(run())


def test_mcp_diet_allergen_unsafe_and_closed_restaurant_enforcement(client, db_session):
    _seed_sample_catalog(db_session)
    veg_peanut_token = _eval_token(client, diet="veg", allergens=["peanut"])
    jain_token = _eval_token(client, diet="jain")

    async def run():
        async with _mcp_session(db_session, veg_peanut_token) as session:
            # Non-veg dish rejected
            r1 = await session.call_tool(
                "add_to_cart",
                {"restaurant_id": "R001", "dish_id": "D0005", "quantity": 1},
            )
            assert r1.is_error

            # Peanut allergen dish rejected
            r2 = await session.call_tool(
                "add_to_cart",
                {"restaurant_id": "R001", "dish_id": "D0004", "quantity": 1},
            )
            assert r2.is_error

            # Missing allergen info (D0006) rejected
            r3 = await session.call_tool(
                "add_to_cart",
                {"restaurant_id": "R001", "dish_id": "D0006", "quantity": 1},
            )
            assert r3.is_error

            # Closed restaurant (R003) rejected
            r4 = await session.call_tool(
                "add_to_cart",
                {"restaurant_id": "R003", "dish_id": "D0009", "quantity": 1},
            )
            assert r4.is_error

        async with _mcp_session(db_session, jain_token) as jain_session:
            # Non-Jain veg dish rejected for Jain user
            r5 = await jain_session.call_tool(
                "add_to_cart",
                {"restaurant_id": "R001", "dish_id": "D0001", "quantity": 1},
            )
            assert r5.is_error

    _run_async(run())


def test_mcp_confirmation_security_and_order_lifecycle(client, db_session):
    _seed_sample_catalog(db_session)
    token_a = _eval_token(client, diet="nonveg")
    token_b = _eval_token(client, diet="nonveg")

    async def run():
        async with _mcp_session(db_session, token_a) as session_a:
            # Direct place_order without valid confirmation_id rejected
            direct = await session_a.call_tool(
                "place_order", {"confirmation_id": "fake-confirmation-id"}
            )
            assert direct.is_error

            # Add D0001 qty 2
            add_res = await session_a.call_tool(
                "add_to_cart",
                {"restaurant_id": "R001", "dish_id": "D0001", "quantity": 2},
            )
            cart_data = _parse_tool_json(add_res)
            assert cart_data["subtotal"] == 400
            assert cart_data["dietary_profile"]["validated"] is True

            # View cart
            view_res = await session_a.call_tool("view_cart", {})
            assert _parse_tool_json(view_res)["total"] == 455

            # Preview order -> generates confirmation_id
            prev1 = _parse_tool_json(
                await session_a.call_tool("preview_order", {})
            )
            conf1 = prev1["confirmation_id"]
            assert len(conf1) >= 32
            assert prev1["total"] == 455

            # Cart modification invalidates conf1
            await session_a.call_tool(
                "add_to_cart",
                {"restaurant_id": "R001", "dish_id": "D0002", "quantity": 1},
            )
            stale = await session_a.call_tool(
                "place_order", {"confirmation_id": conf1}
            )
            assert stale.is_error

            # Preview again -> conf2
            prev2 = _parse_tool_json(
                await session_a.call_tool("preview_order", {})
            )
            conf2 = prev2["confirmation_id"]
            assert conf2 != conf1

            # User B cannot view User A's cart or use conf2
            async with _mcp_session(db_session, token_b) as session_b:
                b_cart = _parse_tool_json(await session_b.call_tool("view_cart", {}))
                assert b_cart["items"] == []

                b_place = await session_b.call_tool(
                    "place_order", {"confirmation_id": conf2}
                )
                assert b_place.is_error

            # Expire conf2 manually and verify rejection, then preview conf3
            row = db_session.get(OrderConfirmation, conf2)
            row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
            db_session.commit()

            expired_place = await session_a.call_tool(
                "place_order", {"confirmation_id": conf2}
            )
            assert expired_place.is_error

            # Fresh preview conf3 -> place_order succeeds
            prev3 = _parse_tool_json(
                await session_a.call_tool("preview_order", {})
            )
            conf3 = prev3["confirmation_id"]

            placed = _parse_tool_json(
                await session_a.call_tool("place_order", {"confirmation_id": conf3})
            )
            order_id = placed["order_id"]
            assert placed["status"] == "PLACED"

            # Reused confirmation rejected (prevents duplicate orders)
            reused = await session_a.call_tool(
                "place_order", {"confirmation_id": conf3}
            )
            assert reused.is_error
            orders_count = len(db_session.scalars(select(Order)).all())
            assert orders_count == 1

            # Track order
            tracked = _parse_tool_json(
                await session_a.call_tool("track_order", {"order_id": order_id})
            )
            assert tracked["status"] == "PLACED"
            assert tracked["latest_event"]["status"] == "PLACED"

            # User B cannot track or cancel User A's order
            async with _mcp_session(db_session, token_b) as session_b:
                assert (
                    await session_b.call_tool("track_order", {"order_id": order_id})
                ).is_error
                assert (
                    await session_b.call_tool("cancel_order", {"order_id": order_id})
                ).is_error

            # Cancel order while PLACED succeeds
            cancelled = _parse_tool_json(
                await session_a.call_tool("cancel_order", {"order_id": order_id})
            )
            assert cancelled["status"] == "CANCELLED"

            # Second cancel rejected
            assert (
                await session_a.call_tool("cancel_order", {"order_id": order_id})
            ).is_error

    _run_async(run())


def test_mcp_closed_restaurant_rejected_on_place_order(client, db_session):
    _seed_sample_catalog(db_session)
    token = _eval_token(client, diet="nonveg")

    async def run():
        async with _mcp_session(db_session, token) as session:
            await session.call_tool(
                "add_to_cart",
                {"restaurant_id": "R001", "dish_id": "D0001", "quantity": 1},
            )
            prev = _parse_tool_json(await session.call_tool("preview_order", {}))

            r1 = db_session.get(Restaurant, "R001")
            r1.is_open = False
            db_session.commit()

            res = await session.call_tool(
                "place_order", {"confirmation_id": prev["confirmation_id"]}
            )
            assert res.is_error

    _run_async(run())
