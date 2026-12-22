import json
import pytest
from app.models.commerce import Dish, Restaurant
from app.services.dataset_importer import import_dataset


def _make_eval_headers(client, *, diet="nonveg", allergens=None, city="Bengaluru", budget=1000):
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
    return {"Authorization": f"Bearer {resp.json()['token']}"}


def _seed_sample_catalog(db_session):
    r_open = Restaurant(
        id="R001",
        name="Chaat Hub 1",
        city="Bengaluru",
        cuisine="South Indian",
        description="South Indian favourites in Bengaluru, cooked fresh.",
        lat=13.04221,
        lng=77.61355,
        rating=4.7,
        open_hours="10:00-23:00",
        is_open=True,
        price_band=2,
    )
    r_other = Restaurant(
        id="R002",
        name="Spice Garden",
        city="Chennai",
        cuisine="North Indian",
        description="North Indian dishes.",
        lat=13.0827,
        lng=80.2707,
        rating=4.2,
        open_hours="11:00-22:00",
        is_open=True,
        price_band=1,
    )
    r_closed = Restaurant(
        id="R003",
        name="Midnight Kitchen",
        city="Bengaluru",
        cuisine="Chinese",
        description="Closed right now.",
        lat=12.9716,
        lng=77.5946,
        rating=4.0,
        open_hours="18:00-02:00",
        is_open=False,
        price_band=2,
    )
    db_session.add_all([r_open, r_other, r_closed])
    db_session.flush()

    dishes = [
        Dish(
            id="D0001",
            restaurant_id="R001",
            name="Mysore Masala Dosa",
            veg_type="veg",
            jain_friendly=False,
            spice_level=4,
            allergens=[],
            price=200,
            prep_minutes=10,
            rating=4.5,
            is_available=True,
        ),
        Dish(
            id="D0002",
            restaurant_id="R001",
            name="Jain Plain Idli",
            veg_type="veg",
            jain_friendly=True,
            spice_level=1,
            allergens=[],
            price=120,
            prep_minutes=8,
            rating=4.6,
            is_available=True,
        ),
        Dish(
            id="D0003",
            restaurant_id="R001",
            name="Egg Appam",
            veg_type="egg",
            jain_friendly=False,
            spice_level=2,
            allergens=["egg"],
            price=180,
            prep_minutes=12,
            rating=4.3,
            is_available=True,
        ),
        Dish(
            id="D0004",
            restaurant_id="R001",
            name="Peanut Chutney Dosa",
            veg_type="veg",
            jain_friendly=False,
            spice_level=3,
            allergens=["peanut"],
            price=160,
            prep_minutes=10,
            rating=4.1,
            is_available=True,
        ),
        Dish(
            id="D0005",
            restaurant_id="R001",
            name="Chicken Chettinad",
            veg_type="nonveg",
            jain_friendly=False,
            spice_level=5,
            allergens=[],
            price=320,
            prep_minutes=20,
            rating=4.8,
            is_available=True,
        ),
        Dish(
            id="D0006",
            restaurant_id="R001",
            name="Mystery Bowl",
            veg_type="veg",
            jain_friendly=True,
            spice_level=1,
            allergens=None,
            price=150,
            prep_minutes=10,
            rating=4.0,
            is_available=True,
        ),
        Dish(
            id="D0007",
            restaurant_id="R001",
            name="Sold Out Halwa",
            veg_type="veg",
            jain_friendly=True,
            spice_level=0,
            allergens=["dairy"],
            price=140,
            prep_minutes=5,
            rating=4.2,
            is_available=False,
        ),
        Dish(
            id="D0008",
            restaurant_id="R002",
            name="Paneer Butter Masala",
            veg_type="veg",
            jain_friendly=False,
            spice_level=2,
            allergens=["dairy"],
            price=280,
            prep_minutes=15,
            rating=4.4,
            is_available=True,
        ),
        Dish(
            id="D0009",
            restaurant_id="R003",
            name="Veg Hakka Noodles",
            veg_type="veg",
            jain_friendly=False,
            spice_level=3,
            allergens=["gluten", "soy"],
            price=210,
            prep_minutes=12,
            rating=4.1,
            is_available=True,
        ),
    ]
    db_session.add_all(dishes)
    db_session.commit()


def test_official_dataset_import_and_duplicate_prevention(db_session):
    first = import_dataset(db_session)
    assert first.restaurants_imported == 120
    assert first.restaurants_failed == 0
    assert first.dishes_imported == 3000
    assert first.dishes_failed == 0

    second = import_dataset(db_session)
    assert second.restaurants_imported == 0
    assert second.restaurants_skipped == 120
    assert second.dishes_imported == 0
    assert second.dishes_skipped == 3000


def test_dataset_import_validates_malformed_records(db_session, tmp_path):
    bad_dir = tmp_path / "bad_data"
    bad_dir.mkdir()
    (bad_dir / "restaurants.json").write_text(
        json.dumps([{"id": "R900", "name": ""}]), encoding="utf-8"
    )
    (bad_dir / "dishes.json").write_text(
        json.dumps([{"id": "D9000", "restaurant_id": "R999", "name": "Bad"}]),
        encoding="utf-8",
    )

    summary = import_dataset(db_session, dataset_dir=bad_dir)
    assert summary.restaurants_failed == 1
    assert summary.dishes_failed == 1
    assert len(summary.errors) == 2


def test_restaurant_search_filters_and_eta(client, db_session):
    _seed_sample_catalog(db_session)

    # Search by city & cuisine
    res = client.get("/api/restaurants?city=Bengaluru&cuisine=South+Indian")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 1
    assert data["items"][0]["id"] == "R001"
    assert data["items"][0]["eta_available"] is False
    assert data["items"][0]["estimated_minutes"] is None

    # With user coordinates -> ETA is computed
    with_eta = client.get(
        "/api/restaurants?city=Bengaluru&is_open=true&user_lat=13.04&user_lng=77.61"
    )
    assert with_eta.status_code == 200
    eta_items = with_eta.json()["items"]
    assert len(eta_items) == 1
    assert eta_items[0]["eta_available"] is True
    assert eta_items[0]["estimated_minutes"] > 0

    # Search by dish name
    search_res = client.get("/api/restaurants?search=Hakka")
    assert search_res.status_code == 200
    assert search_res.json()["items"][0]["id"] == "R003"


def test_menu_retrieval(client, db_session):
    _seed_sample_catalog(db_session)

    res = client.get("/api/restaurants/R001/menu?jain_only=true")
    assert res.status_code == 200
    body = res.json()
    assert body["restaurant"]["id"] == "R001"
    assert all(d["jain_friendly"] for d in body["items"])

    missing = client.get("/api/restaurants/R999/menu")
    assert missing.status_code == 404


def test_cart_crud_totals_single_restaurant_and_isolation(client, db_session):
    _seed_sample_catalog(db_session)
    headers_a = _make_eval_headers(client, diet="nonveg")
    headers_b = _make_eval_headers(client, diet="nonveg")

    # Add D0001 (₹200) qty 2
    add_res = client.post(
        "/api/cart/items",
        headers=headers_a,
        json={"dish_id": "D0001", "quantity": 2},
    )
    assert add_res.status_code == 200
    cart = add_res.json()
    assert cart["subtotal"] == 400
    assert cart["delivery_fee"] == 35
    assert cart["taxes"] == 20
    assert cart["total"] == 455
    item_id = cart["items"][0]["id"]

    # Update quantity to 3 -> subtotal 600, taxes 30, total 665
    upd_res = client.put(
        f"/api/cart/items/{item_id}",
        headers=headers_a,
        json={"quantity": 3},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["subtotal"] == 600
    assert upd_res.json()["total"] == 665

    # Prevent mixing dishes from different restaurants
    mix_res = client.post(
        "/api/cart/items",
        headers=headers_a,
        json={"dish_id": "D0008", "quantity": 1},
    )
    assert mix_res.status_code == 400
    assert "another restaurant" in mix_res.json()["detail"].lower()

    # User B cannot see or modify User A's cart
    b_cart = client.get("/api/cart", headers=headers_b)
    assert b_cart.status_code == 200
    assert b_cart.json()["items"] == []

    b_update = client.put(
        f"/api/cart/items/{item_id}",
        headers=headers_b,
        json={"quantity": 1},
    )
    assert b_update.status_code == 404


def test_diet_allergen_and_unknown_ingredient_safety(client, db_session):
    _seed_sample_catalog(db_session)

    # Veg user: rejects egg and nonveg
    veg_headers = _make_eval_headers(client, diet="veg")
    assert (
        client.post(
            "/api/cart/items",
            headers=veg_headers,
            json={"dish_id": "D0003", "quantity": 1},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/cart/items",
            headers=veg_headers,
            json={"dish_id": "D0005", "quantity": 1},
        ).status_code
        == 400
    )

    # Jain user: rejects non-Jain veg dish D0001, accepts Jain D0002
    jain_headers = _make_eval_headers(client, diet="jain")
    assert (
        client.post(
            "/api/cart/items",
            headers=jain_headers,
            json={"dish_id": "D0001", "quantity": 1},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/cart/items",
            headers=jain_headers,
            json={"dish_id": "D0002", "quantity": 1},
        ).status_code
        == 200
    )

    # Allergen user ("peanuts" alias -> "peanut"): rejects D0004
    allergy_headers = _make_eval_headers(
        client, diet="veg", allergens=["peanuts"]
    )
    allergy_res = client.post(
        "/api/cart/items",
        headers=allergy_headers,
        json={"dish_id": "D0004", "quantity": 1},
    )
    assert allergy_res.status_code == 400
    assert "peanut" in allergy_res.json()["detail"].lower()

    # Unknown allergen/ingredient metadata (allergens=None) must be rejected
    unknown_res = client.post(
        "/api/cart/items",
        headers=veg_headers,
        json={"dish_id": "D0006", "quantity": 1},
    )
    assert unknown_res.status_code == 400
    assert "missing allergen" in unknown_res.json()["detail"].lower()


def test_closed_restaurant_and_invalid_item_handling(client, db_session):
    _seed_sample_catalog(db_session)
    headers = _make_eval_headers(client, diet="nonveg")

    # Closed restaurant rejected on cart add
    closed_res = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "D0009", "quantity": 1},
    )
    assert closed_res.status_code == 400
    assert "closed" in closed_res.json()["detail"].lower()

    # Unavailable dish rejected
    unavail_res = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "D0007", "quantity": 1},
    )
    assert unavail_res.status_code == 400

    # Invalid quantity rejected
    bad_qty = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "D0001", "quantity": 25},
    )
    assert bad_qty.status_code == 422

    # Restaurant closes AFTER item was added -> order placement rejected
    assert (
        client.post(
            "/api/cart/items",
            headers=headers,
            json={"dish_id": "D0001", "quantity": 1},
        ).status_code
        == 200
    )
    r1 = db_session.get(Restaurant, "R001")
    r1.is_open = False
    db_session.commit()

    order_closed = client.post("/api/orders", headers=headers, json={})
    assert order_closed.status_code == 400
    assert "closed" in order_closed.json()["detail"].lower()


def test_order_creation_ownership_lifecycle_and_cancellation(client, db_session):
    _seed_sample_catalog(db_session)
    headers_a = _make_eval_headers(client, diet="nonveg")
    headers_b = _make_eval_headers(client, diet="nonveg")

    client.post(
        "/api/cart/items",
        headers=headers_a,
        json={"dish_id": "D0001", "quantity": 2},
    )
    order_res = client.post(
        "/api/orders",
        headers=headers_a,
        json={"user_lat": 13.04, "user_lng": 77.61},
    )
    assert order_res.status_code == 201
    order = order_res.json()
    order_id = order["id"]
    assert order["status"] == "PLACED"
    assert order["items"][0]["unit_price"] == 200
    assert order["items"][0]["line_total"] == 400
    assert order["events"][0]["status"] == "PLACED"

    # Cart should be empty after order creation
    assert client.get("/api/cart", headers=headers_a).json()["items"] == []

    # User B cannot access or cancel User A's order
    assert client.get(f"/api/orders/{order_id}", headers=headers_b).status_code == 404
    assert (
        client.post(f"/api/orders/{order_id}/cancel", headers=headers_b).status_code
        == 404
    )

    # Advance lifecycle: PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED
    for expected in ("ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"):
        adv = client.post(f"/api/orders/{order_id}/advance", headers=headers_a)
        assert adv.status_code == 200
        assert adv.json()["status"] == expected
        if expected == "PREPARING":
            # Cancellation must be rejected once PREPARING
            cancel_fail = client.post(
                f"/api/orders/{order_id}/cancel", headers=headers_a
            )
            assert cancel_fail.status_code == 400

    # Advancing past DELIVERED is rejected
    assert (
        client.post(f"/api/orders/{order_id}/advance", headers=headers_a).status_code
        == 400
    )

    # Second order cancelled while still PLACED
    client.post(
        "/api/cart/items",
        headers=headers_a,
        json={"dish_id": "D0002", "quantity": 1},
    )
    order2_id = client.post("/api/orders", headers=headers_a, json={}).json()["id"]
    cancel_ok = client.post(f"/api/orders/{order2_id}/cancel", headers=headers_a)
    assert cancel_ok.status_code == 200
    assert cancel_ok.json()["status"] == "CANCELLED"


def test_checkout_address_and_simulated_payment_validation(client, db_session):
    _seed_sample_catalog(db_session)
    headers = _make_eval_headers(client, diet="veg", budget=1000)

    client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "D0002", "quantity": 1},
    )

    # Missing address when require_address=True is rejected
    no_addr = client.post(
        "/api/orders",
        headers=headers,
        json={"require_address": True, "payment_method": "COD_SIMULATED"},
    )
    assert no_addr.status_code == 400

    # Invalid payment method is rejected
    bad_payment = client.post(
        "/api/orders",
        headers=headers,
        json={
            "delivery_address": "12 Anna Salai",
            "delivery_city": "Chennai",
            "payment_method": "CREDIT_CARD",
            "require_address": True,
        },
    )
    assert bad_payment.status_code == 400

    # Valid UPI_SIMULATED with save_address=True succeeds and updates profile
    ok = client.post(
        "/api/orders",
        headers=headers,
        json={
            "delivery_address": "12 Anna Salai",
            "delivery_city": "Chennai",
            "delivery_phone": "9876543210",
            "payment_method": "UPI_SIMULATED",
            "save_address": True,
            "require_address": True,
        },
    )
    assert ok.status_code == 201
    order_data = ok.json()
    assert order_data["delivery_address"] == "12 Anna Salai"
    assert order_data["delivery_city"] == "Chennai"
    assert order_data["delivery_phone"] == "9876543210"
    assert order_data["payment_method"] == "UPI_SIMULATED"
    assert order_data["payment_status"] == "SIMULATED"

    me = client.get("/api/auth/me", headers=headers).json()
    assert me["profile"]["address"] == "12 Anna Salai"
    assert me["profile"]["city"] == "Chennai"
    assert me["profile"]["phone"] == "9876543210"
