from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from app.models.user import EmailOTP, User
from app.services import auth_service
from app.services.email_service import EmailDeliveryError


def _register_user(client, email="otpuser@example.com", password="password123"):
    resp = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": "OTP Test User",
        },
    )
    assert resp.status_code == 201
    return resp.json()


def test_unverified_account_login_rejected(client):
    _register_user(client, email="unverified@example.com")
    resp = client.post(
        "/api/auth/login",
        json={"email": "unverified@example.com", "password": "password123"},
    )
    assert resp.status_code == 403
    assert "not verified" in resp.json()["detail"].lower()


def test_correct_otp_and_verified_login(client, captured_emails):
    _register_user(client, email="verify@example.com")
    otp = captured_emails[-1]["otp"]

    verify_resp = client.post(
        "/api/auth/verify-email",
        json={"email": "verify@example.com", "otp": otp},
    )
    assert verify_resp.status_code == 200

    login_resp = client.post(
        "/api/auth/login",
        json={"email": "verify@example.com", "password": "password123"},
    )
    assert login_resp.status_code == 200
    assert "access_token" in login_resp.json()


def test_incorrect_otp_rejected(client, captured_emails):
    _register_user(client, email="wrongotp@example.com")
    real_otp = captured_emails[-1]["otp"]
    bad_otp = "000000" if real_otp != "000000" else "111111"

    resp = client.post(
        "/api/auth/verify-email",
        json={"email": "wrongotp@example.com", "otp": bad_otp},
    )
    assert resp.status_code == 400


def test_expired_otp_rejected(client, db_session, captured_emails):
    _register_user(client, email="expired@example.com")
    otp = captured_emails[-1]["otp"]

    otp_row = db_session.scalar(select(EmailOTP).order_by(EmailOTP.id.desc()))
    otp_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.commit()

    resp = client.post(
        "/api/auth/verify-email",
        json={"email": "expired@example.com", "otp": otp},
    )
    assert resp.status_code == 400
    assert "expired" in resp.json()["detail"].lower()


def test_reused_otp_rejected(client, captured_emails):
    _register_user(client, email="reuse@example.com")
    otp = captured_emails[-1]["otp"]

    first = client.post(
        "/api/auth/verify-email",
        json={"email": "reuse@example.com", "otp": otp},
    )
    assert first.status_code == 200

    # Even if user were somehow unverified again or trying to reuse OTP:
    # test password reset OTP reuse explicitly as well.
    client.post("/api/auth/forgot-password", json={"email": "reuse@example.com"})
    reset_otp = captured_emails[-1]["otp"]

    reset_one = client.post(
        "/api/auth/reset-password",
        json={
            "email": "reuse@example.com",
            "otp": reset_otp,
            "new_password": "newpassword123",
            "confirm_password": "newpassword123",
        },
    )
    assert reset_one.status_code == 200

    reset_two = client.post(
        "/api/auth/reset-password",
        json={
            "email": "reuse@example.com",
            "otp": reset_otp,
            "new_password": "anotherpassword123",
            "confirm_password": "anotherpassword123",
        },
    )
    assert reset_two.status_code == 400


def test_max_otp_attempts_enforced(client, captured_emails):
    _register_user(client, email="maxtry@example.com")
    real_otp = captured_emails[-1]["otp"]
    bad_otp = "000000" if real_otp != "000000" else "111111"

    for _ in range(5):
        resp = client.post(
            "/api/auth/verify-email",
            json={"email": "maxtry@example.com", "otp": bad_otp},
        )
        assert resp.status_code == 400

    # Even the correct OTP must now be rejected because max attempts were exceeded.
    final_resp = client.post(
        "/api/auth/verify-email",
        json={"email": "maxtry@example.com", "otp": real_otp},
    )
    assert final_resp.status_code == 400


def test_resend_cooldown_and_previous_otp_invalidation(
    client, db_session, captured_emails
):
    _register_user(client, email="cooldown@example.com")
    first_otp = captured_emails[-1]["otp"]

    # Immediate resend should hit 60-second cooldown
    immediate = client.post(
        "/api/auth/resend-verification",
        json={"email": "cooldown@example.com"},
    )
    assert immediate.status_code == 429

    # Move latest OTP created_at back > 60 seconds
    otp_row = db_session.scalar(select(EmailOTP).order_by(EmailOTP.id.desc()))
    otp_row.created_at = datetime.now(timezone.utc) - timedelta(seconds=65)
    db_session.commit()

    resend_ok = client.post(
        "/api/auth/resend-verification",
        json={"email": "cooldown@example.com"},
    )
    assert resend_ok.status_code == 200
    second_otp = captured_emails[-1]["otp"]

    # Previous OTP should now be invalidated
    old_try = client.post(
        "/api/auth/verify-email",
        json={"email": "cooldown@example.com", "otp": first_otp},
    )
    if first_otp != second_otp:
        assert old_try.status_code == 400

    new_try = client.post(
        "/api/auth/verify-email",
        json={"email": "cooldown@example.com", "otp": second_otp},
    )
    assert new_try.status_code == 200


def test_forgot_password_generic_and_unverified_stays_unverified(
    client, db_session, captured_emails
):
    # Unknown email still returns generic 200
    unknown = client.post(
        "/api/auth/forgot-password",
        json={"email": "nobody@example.com"},
    )
    assert unknown.status_code == 200
    assert len(captured_emails) == 0

    # Unverified account resets password -> must remain unverified
    _register_user(client, email="stillunverified@example.com")
    forgot = client.post(
        "/api/auth/forgot-password",
        json={"email": "stillunverified@example.com"},
    )
    assert forgot.status_code == 200
    reset_otp = captured_emails[-1]["otp"]

    reset_resp = client.post(
        "/api/auth/reset-password",
        json={
            "email": "stillunverified@example.com",
            "otp": reset_otp,
            "new_password": "newpassword123",
            "confirm_password": "newpassword123",
        },
    )
    assert reset_resp.status_code == 200

    user = db_session.scalar(
        select(User).where(User.email == "stillunverified@example.com")
    )
    assert user.is_verified is False

    login_attempt = client.post(
        "/api/auth/login",
        json={"email": "stillunverified@example.com", "password": "newpassword123"},
    )
    assert login_attempt.status_code == 403


def test_password_reset_invalidates_old_password_and_sessions(
    client, captured_emails
):
    _register_user(client, email="resetflow@example.com", password="oldpassword123")
    verify_otp = captured_emails[-1]["otp"]
    client.post(
        "/api/auth/verify-email",
        json={"email": "resetflow@example.com", "otp": verify_otp},
    )

    login_old = client.post(
        "/api/auth/login",
        json={"email": "resetflow@example.com", "password": "oldpassword123"},
    )
    assert login_old.status_code == 200
    old_token = login_old.json()["access_token"]

    # Request reset OTP and verify it
    client.post(
        "/api/auth/forgot-password",
        json={"email": "resetflow@example.com"},
    )
    reset_otp = captured_emails[-1]["otp"]

    verify_reset = client.post(
        "/api/auth/verify-reset-otp",
        json={"email": "resetflow@example.com", "otp": reset_otp},
    )
    assert verify_reset.status_code == 200

    # Reset password
    reset_resp = client.post(
        "/api/auth/reset-password",
        json={
            "email": "resetflow@example.com",
            "otp": reset_otp,
            "new_password": "newpassword456",
            "confirm_password": "newpassword456",
        },
    )
    assert reset_resp.status_code == 200

    # Old JWT session must be invalidated
    me_old = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {old_token}"},
    )
    assert me_old.status_code == 401

    # Old password must be rejected
    old_pw_login = client.post(
        "/api/auth/login",
        json={"email": "resetflow@example.com", "password": "oldpassword123"},
    )
    assert old_pw_login.status_code == 401

    # New password succeeds
    new_pw_login = client.post(
        "/api/auth/login",
        json={"email": "resetflow@example.com", "password": "newpassword456"},
    )
    assert new_pw_login.status_code == 200


def test_email_delivery_failure_returns_503(client, db_session, monkeypatch):
    def fail_send_email(*, to_email, subject, text_body, html_body):
        raise EmailDeliveryError("Email delivery is not configured.")

    monkeypatch.setattr(auth_service, "send_email", fail_send_email)

    resp = client.post(
        "/api/auth/register",
        json={
            "email": "failmail@example.com",
            "password": "password123",
            "full_name": "Fail Mail",
        },
    )
    assert resp.status_code == 503
    assert "not configured" in resp.json()["detail"].lower()

    # Rollback ensures no dangling unverified user is left behind
    user = db_session.scalar(
        select(User).where(User.email == "failmail@example.com")
    )
    assert user is None


def test_smtp_failure_falls_back_to_brevo_https(monkeypatch):
    from types import SimpleNamespace
    from app.services import email_service

    fake_settings = SimpleNamespace(
        email_transport="smtp",
        app_env="production",
        smtp_host="smtp.gmail.com",
        smtp_port=587,
        smtp_username="user@example.com",
        smtp_password="secret",
        smtp_from_email="user@example.com",
        smtp_from_name="Twiggy Genie",
        smtp_use_tls=True,
        brevo_api_key="xkeysib-test",
        resend_api_key="",
    )
    monkeypatch.setattr(email_service, "get_settings", lambda: fake_settings)

    class BlockedSMTP:
        def __init__(self, *args, **kwargs):
            raise OSError("Network unreachable")

    monkeypatch.setattr(email_service.smtplib, "SMTP", BlockedSMTP)

    called = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

    def fake_post(url, headers=None, json=None, timeout=None):
        called["url"] = url
        called["to"] = json["to"][0]["email"]
        return FakeResponse()

    monkeypatch.setattr(email_service.httpx, "post", fake_post)

    email_service.send_email(
        to_email="newuser@example.com",
        subject="Verify",
        text_body="Code 123456",
        html_body="<p>123456</p>",
    )
    assert called == {
        "url": "https://api.brevo.com/v3/smtp/email",
        "to": "newuser@example.com",
    }
