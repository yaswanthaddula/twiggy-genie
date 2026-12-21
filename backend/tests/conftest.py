import re
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import create_app
from app.mcp import set_db_override_resolver
from app.services import auth_service
from app.services.rate_limiter import reset_rate_limiter


@pytest.fixture()
def db_session(tmp_path):
    """Provide an isolated SQLite test database per test."""
    db_file = tmp_path / "test_twiggy_genie.db"
    test_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    Base.metadata.create_all(bind=test_engine)

    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


@pytest.fixture()
def captured_emails(monkeypatch):
    """Capture outgoing emails in memory during tests."""
    sent = []

    def fake_send_email(*, to_email, subject, text_body, html_body):
        match = re.search(r"\b(\d{6})\b", text_body)
        sent.append(
            {
                "to_email": to_email,
                "subject": subject,
                "text_body": text_body,
                "html_body": html_body,
                "otp": match.group(1) if match else None,
            }
        )

    monkeypatch.setattr(auth_service, "send_email", fake_send_email)
    return sent


@pytest.fixture()
def client(db_session, captured_emails):
    """FastAPI TestClient wired to the isolated test database and email capture."""
    reset_rate_limiter()
    test_app = create_app()

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    test_app.dependency_overrides[get_db] = override_get_db
    set_db_override_resolver(lambda: test_app.dependency_overrides.get(get_db))
    with TestClient(test_app) as test_client:
        yield test_client
    test_app.dependency_overrides.clear()
    reset_rate_limiter()
