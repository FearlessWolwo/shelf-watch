from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.session import get_db
from app.main import app
from app.models.alert import Alert, AlertType
from app.models.product import Product
from app.models.stock_movement import StockMovement
from app.models.user import User
from app.services.auth import SESSION_COOKIE_NAME, create_session_token, hash_password
from app.services.stock import deactivate_restock_alert


def _auth_client(db_session: Session) -> tuple[TestClient, User]:
    user = User(
        username="stocker",
        display_name="Stock Worker",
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


def test_stock_manager_add_remove_and_alert_transitions(db_session: Session) -> None:
    client, user = _auth_client(db_session)
    try:
        product = Product(
            name="Pine Shelf",
            code="SHF-01",
            available_count=10,
            critical_low_stock_amount=5,
            created_by=user.id,
        )
        db_session.add(product)
        db_session.commit()
        db_session.refresh(product)

        # Cannot remove more than available_count
        bad_resp = client.post(
            f"/products/{product.id}/stock",
            data={"operation": "remove", "amount": "11"},
        )
        assert bad_resp.status_code == 400
        assert "Cannot remove more than the available count." in bad_resp.text
        assert 'value="11"' in bad_resp.text

        # Add stock -> creates RECENTLY_RESTOCKED alert
        add_resp = client.post(
            f"/products/{product.id}/stock",
            data={"operation": "add", "amount": "5"},
            follow_redirects=False,
        )
        assert add_resp.status_code == 303
        db_session.refresh(product)
        assert product.available_count == 15

        active_alerts = (
            db_session.query(Alert)
            .filter(Alert.product_id == product.id, Alert.is_active.is_(True))
            .all()
        )
        assert len(active_alerts) == 1
        assert active_alerts[0].alert_type == AlertType.RECENTLY_RESTOCKED

        # Remove stock down to critical low -> deactivates restock alert and creates CRITICAL_LOW
        rem_resp = client.post(
            f"/products/{product.id}/stock",
            data={"operation": "remove", "amount": "11"},
            follow_redirects=False,
        )
        assert rem_resp.status_code == 303
        db_session.refresh(product)
        assert product.available_count == 4

        active_alerts = (
            db_session.query(Alert)
            .filter(Alert.product_id == product.id, Alert.is_active.is_(True))
            .all()
        )
        assert len(active_alerts) == 1
        assert active_alerts[0].alert_type == AlertType.CRITICAL_LOW
        movement_count = (
            db_session.query(StockMovement).filter(StockMovement.product_id == product.id).count()
        )
        assert movement_count == 2

        # Alerts page shows the active alert and links to /products?q=...
        alerts_resp = client.get("/alerts")
        assert alerts_resp.status_code == 200
        assert "Pine Shelf" in alerts_resp.text
        assert "/products?q=Pine%20Shelf" in alerts_resp.text
    finally:
        app.dependency_overrides.clear()


def test_deactivate_restock_alert_job(db_engine: Engine, db_session: Session) -> None:
    user = User(
        username="cleaner",
        display_name="Alert Cleaner",
        password_hash=hash_password("password123"),
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    product = Product(
        name="Maple Desk",
        code="DSK-99",
        available_count=20,
        critical_low_stock_amount=5,
        created_by=user.id,
    )
    db_session.add(product)
    db_session.commit()
    db_session.refresh(product)

    alert = Alert(
        product_id=product.id,
        alert_type=AlertType.RECENTLY_RESTOCKED,
        is_active=True,
        created_by=user.id,
    )
    db_session.add(alert)
    db_session.commit()
    db_session.refresh(alert)

    session_factory = sessionmaker(bind=db_engine, autoflush=False, autocommit=False)
    deactivate_restock_alert(alert.id, session_factory=session_factory)

    db_session.expire_all()
    refreshed = db_session.get(Alert, alert.id)
    assert refreshed is not None
    assert refreshed.is_active is False


def test_restock_alert_visible_only_to_other_users_on_alerts_page(db_session: Session) -> None:
    restocker = User(
        username="restocker",
        display_name="Restocker User",
        password_hash=hash_password("password123"),
    )
    coworker = User(
        username="coworker",
        display_name="Coworker User",
        password_hash=hash_password("password123"),
    )
    db_session.add_all([restocker, coworker])
    db_session.commit()
    db_session.refresh(restocker)
    db_session.refresh(coworker)

    product = Product(
        name="Teak Stool",
        code="STL-01",
        available_count=20,
        critical_low_stock_amount=5,
        created_by=restocker.id,
    )
    db_session.add(product)
    db_session.commit()
    db_session.refresh(product)

    db_session.add(
        Alert(
            product_id=product.id,
            alert_type=AlertType.RECENTLY_RESTOCKED,
            is_active=True,
            created_by=restocker.id,
        )
    )
    db_session.commit()

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    client = TestClient(app)
    try:
        client.cookies.set(SESSION_COOKIE_NAME, create_session_token(restocker.id))
        self_resp = client.get("/alerts")
        assert "Teak Stool" not in self_resp.text

        client.cookies.set(SESSION_COOKIE_NAME, create_session_token(coworker.id))
        other_resp = client.get("/alerts")
        assert "Teak Stool" in other_resp.text
    finally:
        app.dependency_overrides.clear()
