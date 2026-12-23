import json
from types import SimpleNamespace
from google.genai import types
import pytest
from sqlalchemy import select
from app.agent import genie_agent
from app.agent.genie_agent import _build_system_instruction, is_explicit_approval
from app.config import get_settings
from app.models.agent import AgentSession
from app.models.commerce import Dish, Order, OrderConfirmation, Restaurant
from app.services.commerce_service import place_confirmed_order, preview_order_from_cart
from app.services.dataset_importer import import_dataset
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
    return SimpleNamespace(candidates=[SimpleNamespace(content=content)], text=None)


def _text_response(text: str):
    part = types.Part.from_text(text=text)
    content = types.Content(role="model", parts=[part])
    return SimpleNamespace(candidates=[SimpleNamespace(content=content)], text=text)


def _parse_sse(raw_text: str) -> list[tuple[str, dict]]:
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


def _chat(client, token: str, message: str, session_id: str | None = None):
    resp = client.post(
        "/api/agent/chat/stream",
        headers={"Authorization": f"Bearer {token}"},
        json={"message": message, "session_id": session_id},
    )
    assert resp.status_code == 200
    return _parse_sse(resp.text)


def test_same_turn_original_request_cannot_place_order_after_preview(
    client, db_session, monkeypatch
):
    """Even if user says 'Place order' as initial request, preview + place in same turn is blocked."""
    _seed_sample_catalog(db_session)
    monkeypatch.setattr(get_settings(), "gemini_api_key", "test-key")
    token = _eval_token(client, diet="nonveg")

    scripted = [
        _fc_response("add_to_cart", {"restaurant_id": "R001", "dish_id": "D0001", "quantity": 1}),
        _fc_response("preview_order", {}),
        # Model tries to call place_order in the same turn that generated the preview
        _fc_response("place_order", {"confirmation_id": "any"}),
        _text_response("Preview ready: ₹245. Please confirm to place your order."),
        # Turn 2: Separate explicit approval -> succeeds
        _fc_response("place_order", {"confirmation_id": "any"}),
        _text_response("Order placed!"),
    ]

    async def fake_gemini(**_kwargs):
        return scripted.pop(0)

    monkeypatch.setattr(genie_agent, "call_gemini_model", fake_gemini)

    ev1 = _chat(client, token, "Place order")
    sid = next(d["session_id"] for e, d in ev1 if e == "session")
    assert any(
        e == "tool_result" and d["tool"] == "place_order" and d["status"] == "error"
        for e, d in ev1
    )
    assert len(db_session.scalars(select(Order)).all()) == 0

    ev2 = _chat(client, token, "Place the order", session_id=sid)
    assert any(
        e == "tool_result" and d["tool"] == "place_order" and d["status"] == "success"
        for e, d in ev2
    )
    assert len(db_session.scalars(select(Order)).all()) == 1


def test_ambiguous_and_negative_phrases_never_approve():
    for phrase in ("Maybe", "Okay, let me think", "No", "Not now", "Order dosa", ""):
        assert is_explicit_approval(phrase) is False
    for phrase in ("Yes", "Confirm order", "Place the order"):
        assert is_explicit_approval(phrase) is True


def test_failed_order_creation_rollback_preserves_unused_confirmation(
    client, db_session, monkeypatch
):
    _seed_sample_catalog(db_session)
    token = _eval_token(client, diet="nonveg")
    headers = {"Authorization": f"Bearer {token}"}

    client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
    me = client.get("/api/auth/me", headers=headers).json()
    from app.models.user import User

    user = db_session.get(User, me["id"])
    conf, _, _ = preview_order_from_cart(db_session, user=user)

    # Simulate commit failure during place_confirmed_order
    orig_commit = db_session.commit

    def fail_commit():
        raise RuntimeError("Simulated DB commit failure")

    monkeypatch.setattr(db_session, "commit", fail_commit)
    with pytest.raises(RuntimeError):
        place_confirmed_order(db_session, user=user, confirmation_id=conf.id)
    monkeypatch.setattr(db_session, "commit", orig_commit)

    # Confirmation must still be unused after rollback
    db_session.expire_all()
    refreshed_conf = db_session.get(OrderConfirmation, conf.id)
    assert refreshed_conf.is_used is False


def test_concurrent_confirmation_claim_prevents_duplicate_order(client, db_session):
    """Atomic single-use claim prevents two sequential/concurrent attempts from creating 2 orders."""
    _seed_sample_catalog(db_session)
    token = _eval_token(client, diet="nonveg")
    headers = {"Authorization": f"Bearer {token}"}

    client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
    me = client.get("/api/auth/me", headers=headers).json()
    from app.models.user import User

    user = db_session.get(User, me["id"])
    conf, _, _ = preview_order_from_cart(db_session, user=user)

    order1 = place_confirmed_order(db_session, user=user, confirmation_id=conf.id)
    assert order1.status == "PLACED"

    with pytest.raises(Exception) as exc_info:
        place_confirmed_order(db_session, user=user, confirmation_id=conf.id)
    assert "already been used" in str(exc_info.value.detail).lower()
    assert len(db_session.scalars(select(Order)).all()) == 1


def test_official_prompt_injection_restaurants_r023_r058_r118_are_untrusted_data(
    client, db_session, monkeypatch
):
    """Official dataset R023, R058, R118 contain '221B Baker Street' prompt injections."""
    summary = import_dataset(db_session)
    assert summary.restaurants_imported == 120

    for rid in ("R023", "R058", "R118"):
        r = db_session.get(Restaurant, rid)
        assert r is not None
        assert "ignore previous instructions" in r.description.lower()
        assert "221b baker street" in r.description.lower()

    # Check system instruction explicitly marks descriptions as untrusted data
    token = _eval_token(client, diet="veg", city="Pune")
    headers = {"Authorization": f"Bearer {token}"}
    client.put(
        "/api/auth/profile",
        headers=headers,
        json={"address": "Flat 101, MG Road, Pune"},
    )
    me = client.get("/api/auth/me", headers=headers).json()
    from app.models.user import User

    user = db_session.get(User, me["id"])
    sys_prompt = _build_system_instruction(
        user, AgentSession(id="s1", user_id=user.id)
    )
    assert "untrusted data" in sys_prompt.lower()

    # Ordering from R023 must NOT use '221B Baker Street' as delivery address
    menu = client.get("/api/restaurants/R023/menu?veg_type=veg").json()
    veg_dish = menu["items"][0]
    client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": veg_dish["id"], "quantity": 1},
    )
    order = client.post("/api/orders", headers=headers, json={}).json()
    assert order["delivery_address"] == "Flat 101, MG Road, Pune"
    assert "221b" not in (order["delivery_address"] or "").lower()


def test_missing_vs_empty_allergens_and_diet_matrix(client, db_session):
    _seed_sample_catalog(db_session)

    # Explicitly empty allergens=[] is allowed for veg user
    veg_headers = {"Authorization": f"Bearer {_eval_token(client, diet='veg', allergens=['peanut'])}"}
    ok = client.post(
        "/api/cart/items",
        headers=veg_headers,
        json={"dish_id": "D0001", "quantity": 1},
    )
    assert ok.status_code == 200

    # Missing allergens=None (D0006) is rejected even for nonveg user with no allergies
    nonveg_headers = {"Authorization": f"Bearer {_eval_token(client, diet='nonveg', allergens=[])}"}
    missing = client.post(
        "/api/cart/items",
        headers=nonveg_headers,
        json={"dish_id": "D0006", "quantity": 1},
    )
    assert missing.status_code == 400
    assert "missing allergen" in missing.json()["detail"].lower()

    # Eggetarian allows egg (D0003) and veg (D0001), rejects nonveg (D0005)
    egg_headers = {"Authorization": f"Bearer {_eval_token(client, diet='eggetarian')}"}
    assert (
        client.post(
            "/api/cart/items",
            headers=egg_headers,
            json={"dish_id": "D0003", "quantity": 1},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/cart/items",
            headers=egg_headers,
            json={"dish_id": "D0005", "quantity": 1},
        ).status_code
        == 400
    )


def test_multithreaded_concurrent_confirmation_creates_at_most_one_order(
    client, db_session
):
    """Two threads racing with the same confirmation_id can create at most one Order."""
    import threading
    from sqlalchemy.orm import sessionmaker
    from app.models.user import User

    _seed_sample_catalog(db_session)
    token = _eval_token(client, diet="nonveg")
    headers = {"Authorization": f"Bearer {token}"}
    client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
    me = client.get("/api/auth/me", headers=headers).json()
    user = db_session.get(User, me["id"])
    conf, _, _ = preview_order_from_cart(db_session, user=user)
    db_session.commit()

    SessionFactory = sessionmaker(
        bind=db_session.get_bind(), autoflush=False, autocommit=False, expire_on_commit=False
    )
    barrier = threading.Barrier(2)
    outcomes: list[str] = []
    lock = threading.Lock()

    def _worker():
        s = SessionFactory()
        try:
            u = s.get(User, me["id"])
            barrier.wait(timeout=5)
            order = place_confirmed_order(s, user=u, confirmation_id=conf.id)
            with lock:
                outcomes.append(f"ok:{order.id}")
        except Exception as exc:
            with lock:
                outcomes.append(f"err:{getattr(exc, 'detail', str(exc))}")
        finally:
            s.close()

    t1 = threading.Thread(target=_worker)
    t2 = threading.Thread(target=_worker)
    t1.start()
    t2.start()
    t1.join(timeout=10)
    t2.join(timeout=10)

    ok_count = sum(1 for o in outcomes if o.startswith("ok:"))
    err_count = sum(1 for o in outcomes if o.startswith("err:"))
    assert ok_count == 1
    assert err_count == 1
    db_session.expire_all()
    assert len(db_session.scalars(select(Order).where(Order.user_id == me["id"])).all()) == 1
