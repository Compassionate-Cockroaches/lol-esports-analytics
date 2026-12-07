"""Test fixtures.

The suite runs against an in-memory SQLite database and never touches MySQL.
DATABASE_URL is set to a MySQL URL that is never connected to, because the
application builds its engine at import time; the session dependency is
overridden below so every request uses the SQLite engine instead.
"""

import os

os.environ.setdefault("DATABASE_URL", "mysql+pymysql://test:test@localhost:3306/test")
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-used-outside-tests")
os.environ.setdefault("ALGORITHM", "HS256")
os.environ.setdefault("CORS_ORIGINS", "http://localhost:5173")

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

import app.main as main_module
from app.core.database import get_session
from app.core.security import create_access_token, get_password_hash
from app.models.user import User

# Importing the app registers a startup hook that creates tables on the real
# database. Tests own their schema, so the hook is replaced with a no-op.
main_module.create_db_and_tables = lambda: None


@pytest.fixture(name="engine")
def engine_fixture():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    yield engine
    SQLModel.metadata.drop_all(engine)


@pytest.fixture(name="session")
def session_fixture(engine):
    with Session(engine) as session:
        yield session


@pytest.fixture(name="client")
def client_fixture(session):
    def override_get_session():
        yield session

    main_module.app.dependency_overrides[get_session] = override_get_session
    with TestClient(main_module.app) as client:
        yield client
    main_module.app.dependency_overrides.clear()


@pytest.fixture(name="make_user")
def make_user_fixture(session):
    """Create a user directly in the database, bypassing the API."""

    def _make_user(username="someone", role="public", disabled=False, password="correct-horse"):
        user = User(
            username=username,
            email=f"{username}@example.com",
            full_name=username.title(),
            hashed_password=get_password_hash(password),
            role=role,
            disabled=disabled,
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        return user

    return _make_user


@pytest.fixture(name="auth_headers")
def auth_headers_fixture():
    """Bearer header for a username, signed the way the app signs tokens."""

    def _auth_headers(username):
        return {"Authorization": f"Bearer {create_access_token({'sub': username})}"}

    return _auth_headers
