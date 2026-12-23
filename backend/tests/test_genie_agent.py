import json
from types import SimpleNamespace
from google.genai import types
from sqlalchemy import select
from app.agent import genie_agent
from app.config import get_settings
from app.models.commerce import Dish, Order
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


def _fc_response(name: str, args: dict):
    part = types.Part(function_call=types.FunctionCall(name=name, args=args))
    content = types.Content(role="model", parts=[part])
    return SimpleNamespace(
        candidates=[SimpleNamespace(content=content)],
        text=None,
    )


def _text_response(text: str):
    part = types.Part.from_text(text=text)
    content = types.Content(role="model", parts=[part])
    return SimpleNamespace(
        candidates=[SimpleNamespace(content=content)],
        text=text,
    )


def _parse_sse_events(raw_text: str) -> list[tuple[str, dict]]:
    events = []
    for frame in raw_text.split("\n\n"):
        if not frame.strip():
            continue
        ev = "message"
        data_lines = []
        for line in frame.split("\n"):
            if line.startswith("event:"):
                ev = line[6:].strip()
            elif line.startswith("data:"):
                data_lines.append(line[5:].strip())
        if data_lines:
            events.append((ev, json.loads("\n".join(data_lines))))
    return events


def _chat(client, token: str, message: str, session_id: str | None = None, **extra):
    payload = {"message": message, "session_id": session_id, **extra}
    resp = client.post(
        "/api/agent/chat/stream",
        headers={"Authorization": f"Bearer {token}"},
        json=payload,
    )
    assert resp.status_code == 200
    return _parse_sse_events(resp.text)


def test_agent_requires_valid_token_and_reports_missing_api_key(client, monkeypatch):
    # Invalid / missing token rejected
    assert (
        client.post("/api/agent/chat/stream", json={"message": "hi"}).status_code
        == 401
    )
    assert (
        client.post(
            "/api/agent/chat/stream",
            headers={"Authorization": "Bearer bad.token"},
            json={"message": "hi"},
        ).status_code
        == 401
    )

    # Missing GEMINI_API_KEY returns honest SSE error event
    token = _eval_token(client)
    monkeypatch.setattr(get_settings(), "gemini_api_key", "")
    events = _chat(client, token, "Find food")
    assert events[0][0] == "error"
    assert "gemini_api_key" in events[0][1]["detail"].lower()


def test_agent_search_veg_jain_budget_eta_and_allergen_failure(
    client, db_session, monkeypatch
):
    _seed_sample_catalog(db_session)
    monkeypatch.setattr(get_settings(), "gemini_api_key", "test-key")
    token = _eval_token(client, diet="veg", allergens=["peanut"], city="Bengaluru")

    scripted = [
        _fc_response(
            "search_restaurants",
            {"city": "Bengaluru", "veg_only": True, "jain_only": True, "max_price": 300},
        ),
        _fc_response(
            "add_to_cart",
            {"restaurant_id": "R001", "dish_id": "D0004", "quantity": 1},
        ),
        _text_response("Found R001, but Peanut Chutney Dosa was rejected due to your peanut allergy."),
    ]

    async def fake_gemini(**_kwargs):
        return scripted.pop(0)

    monkeypatch.setattr(genie_agent, "call_gemini_model", fake_gemini)

    events = _chat(
        client,
        token,
        "Find Jain food under 300 with ETA",
        user_lat=13.04,
        user_lng=77.61,
    )
    tool_results = [d for e, d in events if e == "tool_result"]
    assert tool_results[0]["tool"] == "search_restaurants"
    assert tool_results[0]["status"] == "success"
    assert tool_results[0]["result"]["items"][0]["eta_available"] is True
    assert tool_results[1]["tool"] == "add_to_cart"
    assert tool_results[1]["status"] == "error"
    assert "peanut" in tool_results[1]["error"].lower()


def test_agent_clarifying_question_and_multi_turn_cart_edits(
    client, db_session, monkeypatch
):
    _seed_sample_catalog(db_session)
    monkeypatch.setattr(get_settings(), "gemini_api_key", "test-key")
    token = _eval_token(client, diet="veg")

    scripted = [
        # Turn 1: Ambiguous request -> clarifying question
        _text_response("Which cuisine or budget would you prefer in Bengaluru?"),
        # Turn 2: Add D0001 qty 1
        _fc_response("add_to_cart", {"restaurant_id": "R001", "dish_id": "D0001", "quantity": 1}),
        _text_response("Added Mysore Masala Dosa to your cart."),
        # Turn 3: "Make it two" -> update_cart_item qty 2
        _fc_response("update_cart_item", {"item_id": 1, "quantity": 2}),
        _text_response("Updated Mysore Masala Dosa quantity to 2."),
        # Turn 4: Replace with D0002 -> remove item 1, add D0002
        _fc_response("update_cart_item", {"item_id": 1, "quantity": 0}),
        _fc_response("add_to_cart", {"restaurant_id": "R001", "dish_id": "D0002", "quantity": 1}),
        _text_response("Replaced with Jain Plain Idli."),
    ]

    async def fake_gemini(**_kwargs):
        return scripted.pop(0)

    monkeypatch.setattr(genie_agent, "call_gemini_model", fake_gemini)

    ev1 = _chat(client, token, "Order something good")
    sid = next(d["session_id"] for e, d in ev1 if e == "session")
    assert "cuisine" in "".join(d["delta"] for e, d in ev1 if e == "text_delta").lower()

    _chat(client, token, "Add Mysore Masala Dosa", session_id=sid)
    _chat(client, token, "Make it two", session_id=sid)
    _chat(client, token, "Replace it with Jain Plain Idli", session_id=sid)

    cart = client.get("/api/cart", headers={"Authorization": f"Bearer {token}"}).json()
    assert len(cart["items"]) == 1
    assert cart["items"][0]["dish_id"] == "D0002"


def test_agent_confirmation_gates_yes_no_ambiguous_and_cart_change(
    client, db_session, monkeypatch
):
    _seed_sample_catalog(db_session)
    monkeypatch.setattr(get_settings(), "gemini_api_key", "test-key")
    token = _eval_token(client, diet="nonveg")

    scripted = [
        # Turn 1: Add & preview
        _fc_response("add_to_cart", {"restaurant_id": "R001", "dish_id": "D0001", "quantity": 1}),
        _fc_response("preview_order", {}),
        _text_response("Order total is ₹245. Would you like me to place this order?"),
        # Turn 2: Ambiguous "maybe" -> LLM tries place_order, backend MUST block it!
        _fc_response("place_order", {"confirmation_id": "anything"}),
        _text_response("Please reply with an explicit 'yes' or 'confirm' to place the order."),
        # Turn 3: User says "no" -> LLM tries place_order, backend MUST block it!
        _fc_response("place_order", {"confirmation_id": "anything"}),
        _text_response("Okay, I will not place the order."),
        # Turn 4: Cart changes -> invalidates previous confirmation
        _fc_response("add_to_cart", {"restaurant_id": "R001", "dish_id": "D0002", "quantity": 1}),
        _text_response("Added Jain Plain Idli. Let me know when to preview again."),
        # Turn 5: "Yes" without fresh preview -> blocked until preview_order runs
        _fc_response("place_order", {"confirmation_id": "stale"}),
        _fc_response("preview_order", {}),
        _text_response("Updated total is ₹371. Please confirm to place."),
        # Turn 6: Explicit "Yes" -> place_order succeeds!
        _fc_response("place_order", {"confirmation_id": "ignored-uses-session-conf"}),
        _text_response("Your order has been placed!"),
    ]

    async def fake_gemini(**_kwargs):
        return scripted.pop(0)

    monkeypatch.setattr(genie_agent, "call_gemini_model", fake_gemini)

    ev1 = _chat(client, token, "Order Mysore Masala Dosa")
    sid = next(d["session_id"] for e, d in ev1 if e == "session")

    ev_ambig = _chat(client, token, "Maybe, I guess", session_id=sid)
    assert any(
        e == "tool_result" and d["tool"] == "place_order" and d["status"] == "error"
        for e, d in ev_ambig
    )
    assert len(db_session.scalars(select(Order)).all()) == 0

    ev_no = _chat(client, token, "No, don't order", session_id=sid)
    assert any(
        e == "tool_result" and d["tool"] == "place_order" and d["status"] == "error"
        for e, d in ev_no
    )
    assert len(db_session.scalars(select(Order)).all()) == 0

    _chat(client, token, "Also add Jain Plain Idli", session_id=sid)
    ev_stale = _chat(client, token, "Yes", session_id=sid)
    assert any(
        e == "tool_result" and d["tool"] == "place_order" and d["status"] == "error"
        for e, d in ev_stale
    )

    ev_yes = _chat(client, token, "Yes", session_id=sid)
    assert any(
        e == "tool_result" and d["tool"] == "place_order" and d["status"] == "success"
        for e, d in ev_yes
    )
    assert len(db_session.scalars(select(Order)).all()) == 1


def test_agent_high_value_order_above_2000_requires_extra_approval_and_isolation(
    client, db_session, monkeypatch
):
    _seed_sample_catalog(db_session)
    # Add an expensive dish (> ₹2,000)
    db_session.add(
        Dish(
            id="D9001",
            restaurant_id="R001",
            name="Royal Feast Platter",
            veg_type="veg",
            jain_friendly=True,
            spice_level=2,
            allergens=[],
            price=2200,
            prep_minutes=25,
            rating=4.9,
            is_available=True,
        )
    )
    db_session.commit()

    monkeypatch.setattr(get_settings(), "gemini_api_key", "test-key")
    token_a = _eval_token(client, diet="veg", budget=3000)
    token_b = _eval_token(client, diet="veg", budget=3000)

    scripted = [
        _fc_response("add_to_cart", {"restaurant_id": "R001", "dish_id": "D9001", "quantity": 1}),
        _fc_response("preview_order", {}),
        _text_response("Total is ₹2345 (over ₹2,000). Confirm?"),
        # First "Yes" -> blocked because high-value order requires additional explicit approval
        _fc_response("place_order", {"confirmation_id": "pending"}),
        _text_response("This order exceeds ₹2,000. Please confirm one more time."),
        # Second "Yes" -> allowed!
        _fc_response("place_order", {"confirmation_id": "pending"}),
        _text_response("High-value order placed!"),
    ]

    async def fake_gemini(**_kwargs):
        return scripted.pop(0)

    monkeypatch.setattr(genie_agent, "call_gemini_model", fake_gemini)

    ev1 = _chat(client, token_a, "Order Royal Feast Platter")
    sid = next(d["session_id"] for e, d in ev1 if e == "session")

    ev_first_yes = _chat(client, token_a, "Yes", session_id=sid)
    assert any(
        e == "tool_result" and d["tool"] == "place_order" and d["status"] == "error"
        for e, d in ev_first_yes
    )
    assert len(db_session.scalars(select(Order)).all()) == 0

    ev_second_yes = _chat(client, token_a, "Yes, confirm order", session_id=sid)
    assert any(
        e == "tool_result" and d["tool"] == "place_order" and d["status"] == "success"
        for e, d in ev_second_yes
    )
    assert len(db_session.scalars(select(Order)).all()) == 1

    # Cross-user conversation isolation: User B cannot access User A's session
    b_get = client.get(
        f"/api/agent/sessions/{sid}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert b_get.status_code == 404


def test_gemini_bounded_retry_recovers_transient_503_and_stops_on_401(monkeypatch):
    """Bounded retry recovers from transient 503/SSL errors and never retries 401."""
    import asyncio
    from unittest.mock import MagicMock

    attempts = {"count": 0}

    def flaky_generate_content(**_kwargs):
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise RuntimeError("503 UNAVAILABLE: temporary spike")
        return _text_response("Recovered response")

    fake_client = MagicMock()
    fake_client.models.generate_content = flaky_generate_content
    monkeypatch.setattr(genie_agent.genai, "Client", lambda api_key: fake_client)
    monkeypatch.setattr(genie_agent, "_compute_backoff_seconds", lambda _e, _a: 0.01)

    res = asyncio.run(
        genie_agent.call_gemini_model(
            model="gemini-3.5-flash-lite",
            api_key="test-key",
            contents=[],
            system_instruction="test",
            tools=[],
            timeout_seconds=5,
        )
    )
    assert attempts["count"] == 3
    assert res.text == "Recovered response"

    # Non-retryable 401 must fail on first attempt
    auth_attempts = {"count": 0}

    def bad_key_generate(**_kwargs):
        auth_attempts["count"] += 1
        raise RuntimeError("401 UNAUTHENTICATED: API key invalid")

    fake_client.models.generate_content = bad_key_generate
    import pytest

    with pytest.raises(RuntimeError, match="401"):
        asyncio.run(
            genie_agent.call_gemini_model(
                model="gemini-3.5-flash-lite",
                api_key="bad-key",
                contents=[],
                system_instruction="test",
                tools=[],
                timeout_seconds=5,
            )
        )
    assert auth_attempts["count"] == 1
