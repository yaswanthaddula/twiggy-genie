def _register_and_verify(client, captured_emails, payload):
    reg = client.post("/api/auth/register", json=payload)
    assert reg.status_code == 201
    otp = captured_emails[-1]["otp"]
    verify = client.post(
        "/api/auth/verify-email",
        json={"email": payload["email"], "otp": otp},
    )
    assert verify.status_code == 200
    login = client.post(
        "/api/auth/login",
        json={"email": payload["email"], "password": payload["password"]},
    )
    assert login.status_code == 200
    return login.json()


def test_register_success_pending_verification(client, captured_emails):
    payload = {
        "email": "aarav@example.com",
        "password": "strongpassword123",
        "full_name": "Aarav Sharma",
        "city": "Bengaluru",
        "diet_preference": "veg",
        "allergens": ["peanuts", "dairy"],
        "default_budget": 450,
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["verification_required"] is True
    assert data["email"] == "aarav@example.com"
    assert "access_token" not in data
    assert len(captured_emails) == 1
    assert captured_emails[0]["otp"] is not None


def test_register_duplicate_email_rejected(client):
    payload = {
        "email": "dup@example.com",
        "password": "strongpassword123",
        "full_name": "User One",
    }
    first = client.post("/api/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post("/api/auth/register", json=payload)
    assert second.status_code == 409


def test_login_success_after_verification(client, captured_emails):
    data = _register_and_verify(
        client,
        captured_emails,
        {
            "email": "login@example.com",
            "password": "mypassword123",
            "full_name": "Login User",
        },
    )
    assert "access_token" in data
    assert data["user"]["email"] == "login@example.com"
    assert data["user"]["is_verified"] is True
    assert "hashed_password" not in data["user"]


def test_login_incorrect_password_rejected(client, captured_emails):
    _register_and_verify(
        client,
        captured_emails,
        {
            "email": "wrongpass@example.com",
            "password": "correctpassword1",
            "full_name": "Test User",
        },
    )
    response = client.post(
        "/api/auth/login",
        json={"email": "wrongpass@example.com", "password": "wrongpassword"},
    )
    assert response.status_code == 401


def test_login_unregistered_email_prompts_signup(client):
    response = client.post(
        "/api/auth/login",
        json={"email": "newuser@example.com", "password": "somepassword123"},
    )
    assert response.status_code == 404
    assert "sign up" in response.json()["detail"].lower()


def test_authenticated_me(client, captured_emails):
    login_data = _register_and_verify(
        client,
        captured_emails,
        {
            "email": "me@example.com",
            "password": "password123",
            "full_name": "Me User",
            "city": "Chennai",
            "diet_preference": "jain",
        },
    )
    token = login_data["access_token"]

    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "me@example.com"
    assert data["profile"]["diet_preference"] == "jain"
    assert data["profile"]["city"] == "Chennai"
    assert "hashed_password" not in data


def test_unauthorized_access_rejected(client):
    no_token = client.get("/api/auth/me")
    assert no_token.status_code == 401

    bad_token = client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer invalid.jwt.token"},
    )
    assert bad_token.status_code == 401

    profile_put = client.put(
        "/api/auth/profile",
        json={"city": "Mumbai"},
    )
    assert profile_put.status_code == 401


def test_profile_update_success(client, captured_emails):
    login_data = _register_and_verify(
        client,
        captured_emails,
        {
            "email": "update@example.com",
            "password": "password123",
            "full_name": "Before Name",
            "city": "Delhi",
            "diet_preference": "veg",
            "default_budget": 300,
        },
    )
    token = login_data["access_token"]

    update_resp = client.put(
        "/api/auth/profile",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "full_name": "After Name",
            "city": "Hyderabad",
            "diet_preference": "eggetarian",
            "allergens": ["peanuts", "soy"],
            "default_budget": 750,
            "address": "12 Green Avenue",
            "phone": "+91 9876543210",
        },
    )
    assert update_resp.status_code == 200
    profile = update_resp.json()
    assert profile["full_name"] == "After Name"
    assert profile["city"] == "Hyderabad"
    assert profile["diet_preference"] == "eggetarian"
    assert profile["allergens"] == ["peanuts", "soy"]
    assert profile["default_budget"] == 750
    assert profile["address"] == "12 Green Avenue"


def test_eval_token_generation_and_uniqueness(client):
    payload = {
        "diet": "veg",
        "allergens": ["peanuts"],
        "city": "Chennai",
        "budget": 500,
    }
    first = client.post("/api/eval/token", json=payload)
    second = client.post("/api/eval/token", json=payload)

    assert first.status_code == 200
    assert second.status_code == 200

    token_one = first.json()["token"]
    token_two = second.json()["token"]
    assert isinstance(token_one, str) and len(token_one) > 20
    assert token_one != token_two

    me_one = client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {token_one}"}
    )
    me_two = client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {token_two}"}
    )
    assert me_one.status_code == 200
    assert me_two.status_code == 200
    assert me_one.json()["id"] != me_two.json()["id"]
    assert me_one.json()["email"] != me_two.json()["email"]


def test_eval_token_authentication(client):
    resp = client.post(
        "/api/eval/token",
        json={
            "diet": "jain",
            "allergens": ["gluten", "dairy"],
            "city": "Ahmedabad",
            "budget": 600,
        },
    )
    assert resp.status_code == 200
    token = resp.json()["token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    data = me.json()
    assert data["profile"]["diet_preference"] == "jain"
    assert data["profile"]["allergens"] == ["gluten", "dairy"]
    assert data["profile"]["city"] == "Ahmedabad"
    assert data["profile"]["default_budget"] == 600


def test_invalid_diet_and_budget_validation(client):
    invalid_eval_diet = client.post(
        "/api/eval/token",
        json={
            "diet": "vegan",
            "allergens": [],
            "city": "Chennai",
            "budget": 500,
        },
    )
    assert invalid_eval_diet.status_code == 422

    invalid_eval_budget = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": [],
            "city": "Chennai",
            "budget": -100,
        },
    )
    assert invalid_eval_budget.status_code == 422

    invalid_register = client.post(
        "/api/auth/register",
        json={
            "email": "bad@example.com",
            "password": "password123",
            "full_name": "Bad Diet",
            "diet_preference": "keto",
            "default_budget": 0,
        },
    )
    assert invalid_register.status_code == 422


def test_password_rule_validation(client):
    for weak_password in ("short1", "onlyletters", "12345678"):
        resp = client.post(
            "/api/auth/register",
            json={
                "email": "weakpw@example.com",
                "password": weak_password,
                "full_name": "Weak PW",
            },
        )
        assert resp.status_code == 422
