from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.main import app
from app.models.product import Product


def test_end_to_end_onboarding_stock_and_recovery_workflow(db_session: Session) -> None:
    """Automate Workflow 1, Workflow 2, and Workflow 4 (error-handling & recovery)."""

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    client = TestClient(app)

    try:
        # 1. Register & Login
        reg_resp = client.post(
            "/register",
            data={
                "username": "e2eworker",
                "display_name": "End To End Worker",
                "password": "password123",
            },
            follow_redirects=False,
        )
        assert reg_resp.status_code == 303
        assert reg_resp.headers["location"] == "/login"

        login_resp = client.post(
            "/login",
            data={"username": "e2eworker", "password": "password123"},
            follow_redirects=False,
        )
        assert login_resp.status_code == 303
        assert login_resp.headers["location"] == "/products"

        # 2. Create Product
        create_resp = client.post(
            "/products/new",
            data={
                "name": "Maple Bookcase",
                "code": "BKC-100",
                "available_count": "12",
                "critical_low_stock_amount": "5",
            },
            follow_redirects=False,
        )
        assert create_resp.status_code == 303

        product = db_session.query(Product).filter(Product.code == "BKC-100").one()

        # 3. Error-handling: attempt to remove more than available_count
        bad_remove = client.post(
            f"/products/{product.id}/stock",
            data={"operation": "remove", "amount": "99"},
        )
        assert bad_remove.status_code == 400
        assert "Cannot remove more than the available count." in bad_remove.text
        assert 'value="99"' in bad_remove.text

        # 4. Recovery: remove valid amount triggering CRITICAL_LOW alert
        ok_remove = client.post(
            f"/products/{product.id}/stock",
            data={"operation": "remove", "amount": "8"},
            follow_redirects=False,
        )
        assert ok_remove.status_code == 303

        # 5. Verify active alert appears on /alerts and links to filtered /products
        alerts_resp = client.get("/alerts")
        assert alerts_resp.status_code == 200
        assert "Maple Bookcase" in alerts_resp.text
        assert "Critical Low" in alerts_resp.text
        assert "/products?q=Maple%20Bookcase" in alerts_resp.text
    finally:
        app.dependency_overrides.clear()
