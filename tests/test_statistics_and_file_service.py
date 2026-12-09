from collections.abc import Generator
from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.statistics import get_file_service_client
from app.db.session import get_db
from app.main import app
from app.models.product import Product
from app.models.stock_movement import StockMovement
from app.models.user import User
from app.services.auth import SESSION_COOKIE_NAME, create_session_token, hash_password
from file_service.main import app as file_service_app


def test_file_service_health_and_export() -> None:
    client = TestClient(file_service_app)
    assert client.get("/health").json() == {"status": "ok"}

    resp = client.post(
        "/export/statistics",
        json={
            "from_date": "2026-12-01",
            "to_date": "2026-12-02",
            "rows": [
                {
                    "date": "2026-12-01",
                    "product_name": "Oak Chair",
                    "product_code": "CHR-01",
                    "added_amount": 10,
                    "removed_amount": 3,
                }
            ],
        },
    )
    assert resp.status_code == 200
    assert "text/csv" in resp.headers["content-type"]
    assert "statistics_2026-12-01_to_2026-12-02.csv" in resp.headers["content-disposition"]
    lines = resp.text.strip().splitlines()
    assert lines[0] == "Date,Product Name,Product Code,Added Amount,Removed Amount"
    assert lines[1] == "2026-12-01,Oak Chair,CHR-01,10,3"


def test_statistics_validation_and_export_via_file_service(db_session: Session) -> None:
    user = User(
        username="analyst",
        display_name="Data Analyst",
        password_hash=hash_password("password123"),
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    product = Product(
        name="Cedar Bench",
        code="BNC-01",
        available_count=15,
        critical_low_stock_amount=5,
        created_by=user.id,
    )
    db_session.add(product)
    db_session.commit()
    db_session.refresh(product)

    db_session.add_all([
        StockMovement(
            product_id=product.id,
            amount=12,
            created_at=datetime(2026, 12, 5, 10, 0, tzinfo=UTC),
            created_by=user.id,
        ),
        StockMovement(
            product_id=product.id,
            amount=-4,
            created_at=datetime(2026, 12, 5, 14, 0, tzinfo=UTC),
            created_by=user.id,
        ),
    ])
    db_session.commit()

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    file_client = TestClient(file_service_app)
    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_file_service_client] = lambda: file_client

    client = TestClient(app)
    client.cookies.set(SESSION_COOKIE_NAME, create_session_token(user.id))
    try:
        bad_resp = client.post(
            "/statistics/export",
            data={"from_date": "2026-12-10", "to_date": "2026-12-05"},
        )
        assert bad_resp.status_code == 400
        assert "From date cannot be after To date." in bad_resp.text

        ok_resp = client.post(
            "/statistics/export",
            data={"from_date": "2026-12-05", "to_date": "2026-12-05"},
        )
        assert ok_resp.status_code == 200
        assert "2026-12-05,Cedar Bench,BNC-01,12,4" in ok_resp.text
    finally:
        app.dependency_overrides.clear()
