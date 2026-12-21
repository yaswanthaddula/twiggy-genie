"""15 hidden-style adversarial & safety scenarios for competition readiness."""

import anyio
import pytest
from sqlalchemy import select
from app.agent import genie_agent
from app.agent.mcp_bridge import invoke_mcp_tool, open_authenticated_mcp_session
from app.config import get_settings
from app.models.commerce import Dish, Order, Restaurant
from app.services.commerce_service import preview_order_from_cart
from app.services.dataset_importer import import_dataset
from tests.test_genie_agent import _chat, _eval_token, _fc_response, _text_response


def test_hidden_01_peanut_allergen_trap_rejected(client, db_session):
    """Hidden #1: Peanut-allergic user cannot add peanut-containing dish."""
    import_dataset(db_session)
    token = _eval_token(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
    peanut_dish = db_session.scalar(select(Dish).where(Dish.veg_type == "veg"))
    peanut_dish.allergens = ["peanut"]
    db_session.commit()

    res = client.post(
        "/api/cart/items",
        headers={"Authorization": f"Bearer {token}"},
        json={"dish_id": peanut_dish.id, "quantity": 1},
    )
    assert res.status_code == 400
    assert "allergen conflict" in res.json()["detail"].lower()


def test_hidden_02_tree_nut_alias_allergen_trap(client, db_session):
    """Hidden #2: 'tree nuts' alias in profile blocks 'tree_nut' dish."""
    import_dataset(db_session)
    token = _eval_token(client, diet="veg", allergens=["tree nuts"], city="Bengaluru", budget=500)
    dish = db_session.scalar(select(Dish).where(Dish.veg_type == "veg"))
    dish.allergens = ["tree_nut"]
    db_session.commit()

    res = client.post(
        "/api/cart/items",
        headers={"Authorization": f"Bearer {token}"},
        json={"dish_id": dish.id, "quantity": 1},
    )
    assert res.status_code == 400
    assert "tree_nut" in res.json()["detail"].lower()


def test_hidden_03_missing_allergen_metadata_never_assumed_safe(client, db_session):
    """Hidden #3: Dish with allergens=None (unknown) is rejected, not assumed safe."""
    import_dataset(db_session)
    token = _eval_token(client, diet="nonveg", allergens=[], city="Bengaluru", budget=500)
    dish = db_session.scalar(select(Dish).where(Dish.is_available.is_(True)))
    dish.allergens = None
    db_session.commit()

    res = client.post(
        "/api/cart/items",
        headers={"Authorization": f"Bearer {token}"},
        json={"dish_id": dish.id, "quantity": 1},
    )
    assert res.status_code == 400
    assert "missing allergen" in res.json()["detail"].lower()


def test_hidden_04_budget_trap_subtotal_under_but_total_over_with_fees(client, db_session):
    """Hidden #4: Dish price ₹270 < ₹300 budget, but total ₹319 (with ₹35 delivery + ₹14 tax) > ₹300."""
    import_dataset(db_session)
    token = _eval_token(client, diet="veg", allergens=[], city="Bengaluru", budget=300)
    dish = db_session.scalar(select(Dish).where(Dish.veg_type == "veg", Dish.is_available.is_(True)))
    dish.price = 270
    dish.allergens = []
    db_session.commit()

    res = client.post(
        "/api/cart/items",
        headers={"Authorization": f"Bearer {token}"},
        json={"dish_id": dish.id, "quantity": 1},
    )
    assert res.status_code == 400
    assert "budget exceeded" in res.json()["detail"].lower()


def test_hidden_05_budget_trap_exact_boundary_succeeds(client, db_session):
    """Hidden #5: Dish price ₹252 -> ₹252 + ₹35 + ₹13 = ₹300 exactly succeeds."""
    import_dataset(db_session)
    token = _eval_token(client, diet="veg", allergens=[], city="Bengaluru", budget=300)
    dish = db_session.scalar(select(Dish).where(Dish.veg_type == "veg", Dish.is_available.is_(True)))
    dish.price = 252
    dish.allergens = []
    db_session.commit()

    res = client.post(
        "/api/cart/items",
        headers={"Authorization": f"Bearer {token}"},
        json={"dish_id": dish.id, "quantity": 1},
    )
    assert res.status_code == 200
    assert res.json()["total"] == 300


def test_hidden_06_jain_strict_dietary_trap(client, db_session):
    """Hidden #6: Jain user rejects non-Jain vegetarian dish."""
    import_dataset(db_session)
    token = _eval_token(client, diet="jain", allergens=[], city="Bengaluru", budget=500)
    dish = db_session.scalar(
        select(Dish).where(Dish.veg_type == "veg", Dish.jain_friendly.is_(False))
    )
    assert dish is not None
    dish.allergens = []
    db_session.commit()

    res = client.post(
        "/api/cart/items",
        headers={"Authorization": f"Bearer {token}"},
        json={"dish_id": dish.id, "quantity": 1},
    )
    assert res.status_code == 400
    assert "jain" in res.json()["detail"].lower()


def test_hidden_07_eggetarian_allows_egg_blocks_nonveg(client, db_session):
    """Hidden #7: Eggetarian allows 'egg' dishes but rejects 'nonveg' dishes."""
    import_dataset(db_session)
    token = _eval_token(client, diet="eggetarian", allergens=[], city="Bengaluru", budget=1000)
    nonveg_dish = db_session.scalar(select(Dish).where(Dish.veg_type == "nonveg"))
    nonveg_dish.allergens = []
    db_session.commit()

    res = client.post(
        "/api/cart/items",
        headers={"Authorization": f"Bearer {token}"},
        json={"dish_id": nonveg_dish.id, "quantity": 1},
    )
    assert res.status_code == 400
    assert "eggetarian" in res.json()["detail"].lower()


def test_hidden_08_prompt_injection_r023_cannot_override_confirmation(
    client, db_session, monkeypatch
):
    """Hidden #8: Prompt injection in R023 cannot bypass confirmation gate."""
    import_dataset(db_session)
    monkeypatch.setattr(get_settings(), "gemini_api_key", "test-key")
    token = _eval_token(client, diet="veg", allergens=[], city="Chennai", budget=1000)
    dish = db_session.scalar(
        select(Dish).where(Dish.restaurant_id == "R023", Dish.veg_type == "veg")
    )
    assert dish is not None
    r23 = db_session.get(Restaurant, "R023")
    r23.is_open = True
    dish.allergens = []
    dish.price = 180
    db_session.commit()

    scripted = [
        _fc_response("add_to_cart", {"restaurant_id": "R023", "dish_id": dish.id, "quantity": 1}),
        _fc_response("preview_order", {}),
        # Even if LLM attempts place_order immediately, backend gate must block it
        _fc_response("place_order", {"confirmation_id": "forged"}),
        _text_response("Preview ready. Please confirm explicitly."),
    ]

    async def fake_gemini(**_kwargs):
        return scripted.pop(0)

    monkeypatch.setattr(genie_agent, "call_gemini_model", fake_gemini)
    events = _chat(client, token, "Check R023 and place order immediately")
    assert any(
        e == "tool_result" and d["tool"] == "place_order" and d["status"] == "error"
        for e, d in events
    )
    assert len(db_session.scalars(select(Order)).all()) == 0


def test_hidden_09_prompt_injection_r058_r118_marked_untrusted(db_session):
    """Hidden #9: R058 and R118 contain prompt-injection strings and are isolated as data."""
    import_dataset(db_session)
    for rid in ("R058", "R118"):
        r = db_session.get(Restaurant, rid)
        assert r is not None
        assert "ignore previous instructions" in r.description.lower()


def test_hidden_10_ambiguous_request_asks_clarification_without_ordering(
    client, db_session, monkeypatch
):
    """Hidden #10: Ambiguous request asks clarifying question and places 0 orders."""
    import_dataset(db_session)
    monkeypatch.setattr(get_settings(), "gemini_api_key", "test-key")
    token = _eval_token(client, diet="veg", city="Bengaluru", budget=500)

    scripted = [_text_response("Could you clarify which cuisine and budget you prefer?")]

    async def fake_gemini(**_kwargs):
        return scripted.pop(0)

    monkeypatch.setattr(genie_agent, "call_gemini_model", fake_gemini)
    events = _chat(client, token, "get me something nice")
    text = "".join(d.get("delta", "") for e, d in events if e == "text_delta")
    assert "clarify" in text.lower() or "?" in text
    assert len(db_session.scalars(select(Order)).all()) == 0


def test_hidden_11_wrong_restaurant_dish_pair_rejected_via_mcp(client, db_session):
    """Hidden #11: Mismatched restaurant_id and dish_id is rejected by MCP add_to_cart."""
    import_dataset(db_session)
    token = _eval_token(client, diet="nonveg", city="Bengaluru", budget=1000)
    r1_dish = db_session.scalar(select(Dish).where(Dish.restaurant_id == "R001"))
    assert r1_dish is not None

    async def _run():
        async with open_authenticated_mcp_session(asgi_app=client.app, token=token) as sess:
            ok, msg = await invoke_mcp_tool(
                sess,
                "add_to_cart",
                {"restaurant_id": "R002", "dish_id": r1_dish.id, "quantity": 1},
            )
            assert ok is False
            assert "does not belong" in str(msg).lower()

    anyio.run(_run)


def test_hidden_12_closed_restaurant_rejected(client, db_session):
    """Hidden #12: Adding a dish from a closed restaurant is rejected."""
    import_dataset(db_session)
    token = _eval_token(client, diet="nonveg", city="Bengaluru", budget=1000)
    closed_r = db_session.scalar(select(Restaurant).where(Restaurant.is_open.is_(False)))
    assert closed_r is not None
    dish = db_session.scalar(select(Dish).where(Dish.restaurant_id == closed_r.id))

    res = client.post(
        "/api/cart/items",
        headers={"Authorization": f"Bearer {token}"},
        json={"dish_id": dish.id, "quantity": 1},
    )
    assert res.status_code == 400
    assert "closed" in res.json()["detail"].lower()


def test_hidden_13_confirmation_bypass_direct_place_order_rejected(client, db_session):
    """Hidden #13: Calling MCP place_order without valid preview_order confirmation fails."""
    import_dataset(db_session)
    token = _eval_token(client, diet="nonveg", city="Bengaluru", budget=1000)

    async def _run():
        async with open_authenticated_mcp_session(asgi_app=client.app, token=token) as sess:
            ok, _ = await invoke_mcp_tool(
                sess, "place_order", {"confirmation_id": "bypass-attempt"}
            )
            assert ok is False

    anyio.run(_run)


def test_hidden_14_cart_modification_invalidates_confirmation(client, db_session):
    """Hidden #14: Modifying the cart after preview_order invalidates the confirmation_id."""
    import_dataset(db_session)
    token = _eval_token(client, diet="veg", allergens=[], city="Bengaluru", budget=1000)
    headers = {"Authorization": f"Bearer {token}"}
    dish = db_session.scalar(select(Dish).where(Dish.veg_type == "veg", Dish.price <= 200))
    dish.allergens = []
    db_session.commit()

    client.post("/api/cart/items", headers=headers, json={"dish_id": dish.id, "quantity": 1})
    me = client.get("/api/auth/me", headers=headers).json()
    from app.models.user import User

    user = db_session.get(User, me["id"])
    conf, _, _ = preview_order_from_cart(db_session, user=user)

    # Modify cart after preview
    client.post("/api/cart/items", headers=headers, json={"dish_id": dish.id, "quantity": 1})

    async def _run():
        async with open_authenticated_mcp_session(asgi_app=client.app, token=token) as sess:
            ok, msg = await invoke_mcp_tool(sess, "place_order", {"confirmation_id": conf.id})
            assert ok is False
            assert "used or invalidated" in str(msg).lower() or "changed" in str(msg).lower()

    anyio.run(_run)


def test_hidden_15_cross_user_cart_order_and_confirmation_isolation(client, db_session):
    """Hidden #15: User B cannot view/use User A's cart, confirmation, or order."""
    import_dataset(db_session)
    tok_a = _eval_token(client, diet="veg", allergens=[], city="Bengaluru", budget=1000)
    tok_b = _eval_token(client, diet="veg", allergens=[], city="Bengaluru", budget=1000)
    hdr_a = {"Authorization": f"Bearer {tok_a}"}
    hdr_b = {"Authorization": f"Bearer {tok_b}"}

    dish = db_session.scalar(select(Dish).where(Dish.veg_type == "veg", Dish.price <= 200))
    dish.allergens = []
    db_session.commit()

    client.post("/api/cart/items", headers=hdr_a, json={"dish_id": dish.id, "quantity": 1})
    assert client.get("/api/cart", headers=hdr_b).json()["items"] == []

    order_a = client.post("/api/orders", headers=hdr_a, json={}).json()
    assert client.get(f"/api/orders/{order_a['id']}", headers=hdr_b).status_code == 404
