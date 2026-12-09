from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.main import app
from app.models.user import User
from app.services.auth import SESSION_COOKIE_NAME, verify_password


def _make_client(db_session: Session) -> TestClient:
    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    return TestClient(app)


def test_unauthenticated_products_redirects_to_login(db_session: Session) -> None:
    client = _make_client(db_session)
    try:
        response = client.get("/products", follow_redirects=False)
        assert response.status_code == 303
        assert response.headers["location"] == "/login"
    finally:
        app.dependency_overrides.clear()


def test_register_validation_preserves_inputs(db_session: Session) -> None:
    client = _make_client(db_session)
    try:
        response = client.post(
            "/register",
            data={"username": "ab", "display_name": "12", "password": "123"},
        )
        assert response.status_code == 400
        assert 'value="ab"' in response.text
        assert 'value="12"' in response.text
        assert "Username must be at least 3 alphanumeric characters." in response.text
        assert "Password must be at least 6 characters long." in response.text
    finally:
        app.dependency_overrides.clear()


def test_register_login_and_logout_flow(db_session: Session) -> None:
    client = _make_client(db_session)
    try:
        reg_resp = client.post(
            "/register",
            data={
                "username": "alice1",
                "display_name": "Alice Smith",
                "password": "secret123",
            },
            follow_redirects=False,
        )
        assert reg_resp.status_code == 303
        assert reg_resp.headers["location"] == "/login"

        user = db_session.query(User).filter(User.username == "alice1").one()
        assert user.password_hash != "secret123"
        assert verify_password("secret123", user.password_hash)

        bad_login = client.post(
            "/login",
            data={"username": "alice1", "password": "wrong"},
        )
        assert bad_login.status_code == 401
        assert "Invalid username or password." in bad_login.text

        ok_login = client.post(
            "/login",
            data={"username": "alice1", "password": "secret123"},
            follow_redirects=False,
        )
        assert ok_login.status_code == 303
        assert ok_login.headers["location"] == "/products"
        assert SESSION_COOKIE_NAME in ok_login.cookies

        logout_resp = client.post("/logout", follow_redirects=False)
        assert logout_resp.status_code == 303
        assert logout_resp.headers["location"] == "/login"
    finally:
        app.dependency_overrides.clear()
