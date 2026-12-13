import os
from datetime import timedelta

# Configure isolated test environment variables BEFORE importing app modules
# so config.py / database.py / main.py never connect to a real database.
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SECRET_KEY"] = "test-secret-key-for-pytest-only"
os.environ["ALGORITHM"] = "HS256"
os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "60"
os.environ["PEXELS_API_KEY"] = "test-pexels-key"
os.environ["CRON_API_KEY"] = "test-cron-api-key"
os.environ["RESEND_API_KEY"] = "re_test_api_key"
os.environ["RESEND_FROM_EMAIL"] = "Re-Card <noreply@re-card.app>"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from crud import crud_user
from database import Base, get_db
from main import app
from routers.auth import create_access_token
from schemas import UserCreate

SQLALCHEMY_TEST_DATABASE_URL = "sqlite:///:memory:"

test_engine = create_engine(
    SQLALCHEMY_TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture()
def db_session():
    """Creates a clean in-memory SQLite schema for each test."""
    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture()
def client(db_session):
    """FastAPI TestClient wired to the isolated test DB session."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def test_user(db_session):
    return crud_user.create_user(
        db_session,
        UserCreate(
            username="testuser",
            password="Password123",
            email="testuser@example.com",
        ),
    )


@pytest.fixture()
def other_user(db_session):
    return crud_user.create_user(
        db_session,
        UserCreate(
            username="otheruser",
            password="Password456",
            email="otheruser@example.com",
        ),
    )


@pytest.fixture()
def auth_headers(test_user):
    token = create_access_token(
        data={"sub": test_user.username},
        expires_delta=timedelta(minutes=30),
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def other_auth_headers(other_user):
    token = create_access_token(
        data={"sub": other_user.username},
        expires_delta=timedelta(minutes=30),
    )
    return {"Authorization": f"Bearer {token}"}
