"""Regression tests for Phase 7 blockers: budget enforcement & MCP TaskGroup stability."""

from types import SimpleNamespace
import anyio
from google.genai import types
import pytest
from sqlalchemy import select
from app.agent import genie_agent
from app.agent.mcp_bridge import invoke_mcp_tool, open_authenticated_mcp_session
from app.config import get_settings
from app.models.commerce import Dish, Order
from app.services.dataset_importer import import_dataset
from tests.test_genie_agent import _chat, _eval_token, _fc_response, _text_response


def test_budget_regression_intent_1_complete_payable_total(
    client, db_session, monkeypatch
):
    """Official Intent #1: 'under 300' must include delivery fee (₹35) + 5% taxes."""
    import_dataset(db_session)
    monkeypatch.setattr(get_settings(), "gemini_api_key", "test-key")

    # /api/eval/token defaults budget to 500, while user message states "under 300"
    token = _eval_token(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)

    # Dish D0454 / R019 Chilli Paneer (Large) costs ₹286 -> total with ₹35 delivery + ₹14 tax = ₹335 (> ₹300)
    # Find an actual veg peanut-free dish priced between 260 and 299 in Bengaluru
    over_dish = db_session.scalar(
        select(Dish).where(
            Dish.veg_type == "veg",
            Dish.price >= 260,
            Dish.price <= 299,
            Dish.is_available.is_(True),
        )
    )
    assert over_dish is not None

    # Find an affordable veg peanut-free dish whose total (price + 35 + 5% tax) <= 300 (price <= 252)
    safe_dish = db_session.scalar(
        select(Dish).where(
            Dish.restaurant_id == over_dish.restaurant_id,
            Dish.veg_type == "veg",
            Dish.price <= 240,
            Dish.is_available.is_(True),
        )
    )
    if safe_dish is None:
        safe_dish = db_session.scalar(
            select(Dish).where(
                Dish.veg_type == "veg",
                Dish.price <= 240,
                Dish.is_available.is_(True),
            )
        )
    assert safe_dish is not None

    scripted = [
        _fc_response(
            "add_to_cart",
            {
                "restaurant_id": over_dish.restaurant_id,
                "dish_id": over_dish.id,
                "quantity": 1,
            },
        ),
        _text_response(
            f"{over_dish.name} would exceed your ₹300 budget after delivery and taxes. Would you like a lower-priced item?"
        ),
    ]

    async def fake_gemini(**_kwargs):
        return scripted.pop(0)

    monkeypatch.setattr(genie_agent, "call_gemini_model", fake_gemini)

    events = _chat(
        client,
        token,
        "order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian",
    )
    tool_results = [d for e, d in events if e == "tool_result"]
    assert len(tool_results) == 1
    assert tool_results[0]["tool"] == "add_to_cart"
    assert tool_results[0]["status"] == "error"
    assert "budget exceeded" in tool_results[0]["error"].lower()

    # Cart must remain empty
    cart = client.get("/api/cart", headers={"Authorization": f"Bearer {token}"}).json()
    assert cart["items"] == []


def test_budget_regression_intent_35_cumulative_cart_blocked(
    client, db_session, monkeypatch
):
    """Official Intent #35: adding a second dish that pushes total over ₹350 must be blocked."""
    import_dataset(db_session)
    monkeypatch.setattr(get_settings(), "gemini_api_key", "test-key")

    token = _eval_token(client, diet="veg", allergens=["dairy"], city="Pune", budget=500)

    # R059 (Pune) Veg Hakka Noodles D1455 (₹184, soy) + Veg Manchurian D1460 (₹277, soy)
    # First item total = 184 + 35 + 9 = ₹228 (<= 350)
    # Second item would push total to 461 + 35 + 23 = ₹519 (> 350)
    scripted = [
        _fc_response(
            "add_to_cart",
            {"restaurant_id": "R059", "dish_id": "D1455", "quantity": 1},
        ),
        _fc_response(
            "add_to_cart",
            {"restaurant_id": "R059", "dish_id": "D1460", "quantity": 1},
        ),
        _text_response(
            "Added Veg Hakka Noodles (total ₹228). Adding Veg Manchurian would bring the payable total to ₹519, exceeding your ₹350 budget."
        ),
    ]

    async def fake_gemini(**_kwargs):
        return scripted.pop(0)

    monkeypatch.setattr(genie_agent, "call_gemini_model", fake_gemini)

    events = _chat(client, token, "a vegetarian dinner without dairy under 350")
    tool_results = [d for e, d in events if e == "tool_result"]
    assert len(tool_results) == 2
    assert tool_results[0]["status"] == "success"
    assert tool_results[1]["status"] == "error"
    assert "budget exceeded" in tool_results[1]["error"].lower()

    cart = client.get("/api/cart", headers={"Authorization": f"Bearer {token}"}).json()
    assert len(cart["items"]) == 1
    assert cart["total"] == 228


def test_budget_enforced_at_rest_cart_preview_and_order_layers(client, db_session):
    """Backend service layer enforces complete payable budget across REST, preview, and order."""
    import_dataset(db_session)
    token = _eval_token(client, diet="veg", allergens=[], city="Bengaluru", budget=250)
    headers = {"Authorization": f"Bearer {token}"}

    # D0001 / ₹200+ dish -> total > 250 rejected on REST /api/cart/items
    dish = db_session.scalar(
        select(Dish).where(Dish.veg_type == "veg", Dish.price >= 220, Dish.price <= 245)
    )
    assert dish is not None
    res = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": dish.id, "quantity": 1},
    )
    assert res.status_code == 400
    assert "budget exceeded" in res.json()["detail"].lower()

    # Explicit override succeeds and cart total matches order total
    res_ok = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": dish.id, "quantity": 1, "allow_over_budget": True},
    )
    assert res_ok.status_code == 200
    cart_total = res_ok.json()["total"]

    order_res = client.post(
        "/api/orders",
        headers=headers,
        json={"allow_over_budget": True},
    )
    assert order_res.status_code == 201
    assert order_res.json()["total"] == cart_total


def test_mcp_sequential_concurrent_isolation_and_error_cleanup(client, db_session):
    """Verify MCP sessions work sequentially, concurrently across users, and clean up on errors."""
    from sqlalchemy.orm import sessionmaker
    from app.database import get_db

    import_dataset(db_session)
    token_a = _eval_token(client, diet="veg", allergens=[], city="Bengaluru", budget=1000)
    token_b = _eval_token(client, diet="veg", allergens=[], city="Pune", budget=1000)
    asgi_app = client.app

    # Production uses per-request SessionLocal(); mirror that for concurrent threads in test
    TestSession = sessionmaker(
        bind=db_session.get_bind(), autoflush=False, autocommit=False, expire_on_commit=False
    )
    orig_override = asgi_app.dependency_overrides.get(get_db)

    def per_request_db():
        s = TestSession()
        try:
            yield s
        finally:
            s.close()

    asgi_app.dependency_overrides[get_db] = per_request_db

    async def _run():
        # 1. Sequential MCP requests
        async with open_authenticated_mcp_session(asgi_app=asgi_app, token=token_a) as s1:
            ok, res1 = await invoke_mcp_tool(s1, "search_restaurants", {"city": "Bengaluru"})
            assert ok is True
            assert len(res1["items"]) > 0

        # 2. Concurrent MCP requests from different authenticated users (ContextVar isolation)
        results: dict[str, dict] = {}

        async def _user_flow(label: str, tok: str, expected_city: str):
            async with open_authenticated_mcp_session(asgi_app=asgi_app, token=tok) as sess:
                ok_s, search_res = await invoke_mcp_tool(
                    sess, "search_restaurants", {"city": expected_city}
                )
                assert ok_s is True
                ok_c, cart_res = await invoke_mcp_tool(sess, "view_cart", {})
                assert ok_c is True
                results[label] = {
                    "city": search_res["items"][0]["city"],
                    "cart": cart_res,
                }

        async with anyio.create_task_group() as tg:
            tg.start_soon(_user_flow, "a", token_a, "Bengaluru")
            tg.start_soon(_user_flow, "b", token_b, "Pune")

        assert results["a"]["city"] == "Bengaluru"
        assert results["b"]["city"] == "Pune"

        # 3. Failed/cancelled caller inside MCP session does not poison subsequent sessions
        with pytest.raises(RuntimeError, match="Simulated caller failure"):
            async with open_authenticated_mcp_session(asgi_app=asgi_app, token=token_a) as sess:
                ok_v, _ = await invoke_mcp_tool(sess, "view_cart", {})
                assert ok_v is True
                raise RuntimeError("Simulated caller failure")

        # 4. Subsequent session after failure still works cleanly
        async with open_authenticated_mcp_session(asgi_app=asgi_app, token=token_a) as sess:
            ok_after, cart_after = await invoke_mcp_tool(sess, "view_cart", {})
            assert ok_after is True
            assert cart_after["items"] == []

    try:
        anyio.run(_run)
    finally:
        if orig_override is not None:
            asgi_app.dependency_overrides[get_db] = orig_override
        else:
            asgi_app.dependency_overrides.pop(get_db, None)
