import threading

from sqlalchemy.orm import Session, sessionmaker

from app.core.observability import ALERTS_TOTAL, STOCK_MOVEMENTS_TOTAL
from app.db.session import SessionLocal
from app.models.alert import Alert, AlertType
from app.models.product import Product
from app.models.stock_movement import StockMovement

RESTOCK_ALERT_TTL_SECONDS = 300.0


def deactivate_restock_alert(
    alert_id: int,
    session_factory: sessionmaker[Session] = SessionLocal,
) -> None:
    """Mark a recently-restocked alert inactive when its TTL expires."""
    db = session_factory()
    try:
        alert = db.get(Alert, alert_id)
        if (
            alert is not None
            and alert.is_active
            and alert.alert_type == AlertType.RECENTLY_RESTOCKED
        ):
            alert.is_active = False
            db.commit()
    finally:
        db.close()


def schedule_restock_alert_cleanup(
    alert_id: int,
    delay_seconds: float = RESTOCK_ALERT_TTL_SECONDS,
    session_factory: sessionmaker[Session] = SessionLocal,
) -> threading.Timer:
    """Schedule background deactivation of a restock alert after delay_seconds."""
    timer = threading.Timer(
        delay_seconds,
        deactivate_restock_alert,
        args=(alert_id, session_factory),
    )
    timer.daemon = True
    timer.start()
    return timer


def _deactivate_existing_alerts(db: Session, product_id: int) -> None:
    """Mark any currently active alert for the product as inactive."""
    active_alerts = (
        db.query(Alert)
        .filter(Alert.product_id == product_id, Alert.is_active.is_(True))
        .all()
    )
    for alert in active_alerts:
        alert.is_active = False


def apply_stock_movement(
    db: Session,
    product: Product,
    user_id: int,
    operation: str,
    amount: int,
    schedule_cleanup: bool = True,
) -> Alert | None:
    """Apply a stock addition or removal, log movement, and trigger alerts."""
    delta = amount if operation == "add" else -amount
    product.available_count += delta

    movement = StockMovement(
        product_id=product.id,
        amount=delta,
        created_by=user_id,
    )
    db.add(movement)

    new_alert: Alert | None = None
    if operation == "add":
        _deactivate_existing_alerts(db, product.id)
        db.flush()
        new_alert = Alert(
            product_id=product.id,
            alert_type=AlertType.RECENTLY_RESTOCKED,
            is_active=True,
            created_by=user_id,
        )
        db.add(new_alert)
    elif product.available_count <= product.critical_low_stock_amount:
        _deactivate_existing_alerts(db, product.id)
        db.flush()
        new_alert = Alert(
            product_id=product.id,
            alert_type=AlertType.CRITICAL_LOW,
            is_active=True,
            created_by=user_id,
        )
        db.add(new_alert)

    db.commit()
    STOCK_MOVEMENTS_TOTAL.labels(operation=operation).inc()
    if new_alert is not None:
        db.refresh(new_alert)
        ALERTS_TOTAL.labels(alert_type=new_alert.alert_type.value).inc()
        if schedule_cleanup and new_alert.alert_type == AlertType.RECENTLY_RESTOCKED:
            schedule_restock_alert_cleanup(new_alert.id)

    return new_alert
