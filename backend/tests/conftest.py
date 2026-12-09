"""Shared pytest fixtures using an isolated SQLite test database."""

from pathlib import Path
import sys
from typing import Generator

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Ensure backend/ is on sys.path
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.rate_limit import rate_limiter
from app.core.security import hash_password
from app.database.seed import seed_defaults
from app.database.session import Base, get_db
from app.main import app
from app.models.models import Subscription, User, UserProfile


@pytest.fixture(scope="function")
def db_session(tmp_path) -> Generator[Session, None, None]:
    db_file = tmp_path / "test_qr_cards.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    session = TestingSessionLocal()
    seed_defaults(session)
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture(scope="function")
def client(db_session: Session) -> Generator[TestClient, None, None]:
    rate_limiter.reset()

    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def register_and_login(
    client: TestClient,
    email: str = "alice@example.com",
    password: str = "StrongPass!1",
    full_name: str = "Alice Dev",
) -> tuple[dict, str]:
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "mobile_number": "+15550001111",
            "password": password,
            "confirm_password": password,
        },
    )
    assert reg.status_code == 201, reg.text
    otp = reg.json()["dev_otp"]
    assert otp is not None

    ver = client.post("/api/auth/verify-email", json={"email": email, "otp": otp})
    assert ver.status_code == 200, ver.text

    login = client.post("/api/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    data = login.json()
    headers = {"Authorization": f"Bearer {data['access_token']}"}
    return data, headers


def create_user_with_role(db_session: Session, email: str, role: str, password: str = "AdminPass!1") -> User:
    u = User(
        full_name=f"{role.title()} User",
        email=email,
        password_hash=hash_password(password),
        role=role,
        status="active",
        is_email_verified=True,
    )
    db_session.add(u)
    db_session.flush()
    db_session.add(UserProfile(user_id=u.id))
    db_session.add(Subscription(user_id=u.id, plan_name="premium", max_cards=999, max_dynamic_qrs=999))
    db_session.commit()
    db_session.refresh(u)
    return u
