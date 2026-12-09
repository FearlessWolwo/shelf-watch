from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.main import app
from app.models.alert import Alert, AlertType
from app.models.product import Product
from app.models.user import User
from app.services.auth import SESSION_COOKIE_NAME, create_session_token, hash_password


def _authenticated_client(db_session: Session) -> tuple[TestClient, User]:
    user = User(
        username="bob123",
        display_name="Bob Builder",
        password_hash=hash_password("password123"),
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    client = TestClient(app)
    client.cookies.set(SESSION_COOKIE_NAME, create_session_token(user.id))
    return client, user


def test_create_product_validation_and_success(db_session: Session) -> None:
    client, user = _authenticated_client(db_session)
    try:
        bad_resp = client.post(
            "/products/new",
            data={
                "name": "Oak Table",
                "code": "TBL-01",
                "available_count": "5",
                "critical_low_stock_amount": "5",
            },
        )
        assert bad_resp.status_code == 400
        assert 'value="Oak Table"' in bad_resp.text
        assert "Available count must be greater than critical low stock amount." in bad_resp.text

        ok_resp = client.post(
            "/products/new",
            data={
                "name": "Oak Table",
                "code": "TBL-01",
                "available_count": "15",
                "critical_low_stock_amount": "5",
            },
            follow_redirects=False,
        )
        assert ok_resp.status_code == 303
        assert ok_resp.headers["location"] == "/products"

        product = db_session.query(Product).filter(Product.code == "TBL-01").one()
        assert product.created_by == user.id
    finally:
        app.dependency_overrides.clear()


def test_list_products_search_filter_sort_and_badges(db_session: Session) -> None:
    client, user = _authenticated_client(db_session)
    try:
        p1 = Product(
            name="Birch Chair",
            code="CHR-10",
            available_count=2,
            critical_low_stock_amount=5,
            created_by=user.id,
        )
        p2 = Product(
            name="Walnut Desk",
            code="DSK-20",
            available_count=25,
            critical_low_stock_amount=5,
            created_by=user.id,
        )
        db_session.add_all([p1, p2])
        db_session.commit()
        db_session.refresh(p1)

        db_session.add(
            Alert(
                product_id=p1.id,
                alert_type=AlertType.RECENTLY_RESTOCKED,
                is_active=True,
                created_by=user.id,
            )
        )
        db_session.commit()

        search_resp = client.get("/products?q=birch")
        assert search_resp.status_code == 200
        assert "Birch Chair" in search_resp.text
        assert "Walnut Desk" not in search_resp.text
        assert "Critical Low" in search_resp.text
        assert "Recently Restocked" in search_resp.text

        filter_resp = client.get("/products?critical_low_only=true")
        assert filter_resp.status_code == 200
        assert "Birch Chair" in filter_resp.text
        assert "Walnut Desk" not in filter_resp.text

        delete_resp = client.post(f"/products/{p1.id}/delete", follow_redirects=False)
        assert delete_resp.status_code == 303
        assert db_session.get(Product, p1.id) is None
    finally:
        app.dependency_overrides.clear()
