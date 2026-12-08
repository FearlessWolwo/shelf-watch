from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Alert,
    AlertType,
    Base,
    Product,
    Statistics,
    StatisticsProduct,
    StockMovement,
    User,
)


def _create_user(db: Session, username: str = "worker1") -> User:
    user = User(
        username=username,
        display_name="Warehouse Worker",
        password_hash="hashed-password-placeholder",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _create_product(db: Session, user_id: int, code: str = "CHR-001") -> Product:
    product = Product(
        name="Oak Chair",
        code=code,
        available_count=20,
        critical_low_stock_amount=5,
        created_by=user_id,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


def test_metadata_contains_all_expected_tables() -> None:
    expected = {
        "users",
        "products",
        "stock_movements",
        "alerts",
        "statistics",
        "statistics_products",
    }
    assert expected.issubset(Base.metadata.tables.keys())


def test_only_one_active_alert_allowed_per_product(db_session: Session) -> None:
    user = _create_user(db_session)
    product = _create_product(db_session, user.id)

    first_alert = Alert(
        product_id=product.id,
        alert_type=AlertType.CRITICAL_LOW,
        is_active=True,
        created_by=user.id,
    )
    db_session.add(first_alert)
    db_session.commit()

    second_active = Alert(
        product_id=product.id,
        alert_type=AlertType.RECENTLY_RESTOCKED,
        is_active=True,
        created_by=user.id,
    )
    db_session.add(second_active)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    first_alert.is_active = False
    db_session.add(
        Alert(
            product_id=product.id,
            alert_type=AlertType.RECENTLY_RESTOCKED,
            is_active=True,
            created_by=user.id,
        )
    )
    db_session.commit()


def test_deleting_product_cascades_related_records(db_session: Session) -> None:
    user = _create_user(db_session)
    product = _create_product(db_session, user.id)

    movement = StockMovement(product_id=product.id, amount=10, created_by=user.id)
    alert = Alert(
        product_id=product.id,
        alert_type=AlertType.RECENTLY_RESTOCKED,
        is_active=True,
        created_by=user.id,
    )
    stats = Statistics(date=date(2026, 12, 8))
    db_session.add_all([movement, alert, stats])
    db_session.flush()

    stats_product = StatisticsProduct(
        statistics_id=stats.id,
        product_id=product.id,
        added_amount=10,
        removed_amount=0,
    )
    db_session.add(stats_product)
    db_session.commit()

    db_session.delete(product)
    db_session.commit()

    assert db_session.query(StockMovement).count() == 0
    assert db_session.query(Alert).count() == 0
    assert db_session.query(StatisticsProduct).count() == 0
    assert db_session.query(Statistics).count() == 1
