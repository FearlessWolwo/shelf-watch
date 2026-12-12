import shutil
from collections.abc import Generator
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.db.session import get_db
from app.main import app
from app.models import Base
from app.models.product import Product
from app.models.stock_movement import StockMovement
from app.models.user import User
from app.services.auth import SESSION_COOKIE_NAME, create_session_token, hash_password


def test_database_outage_and_recovery_during_stock_update(db_session: Session) -> None:
    """Verify /ready and stock updates return 503 during DB outage and recover cleanly."""
    user = User(
        username="recovery_user",
        display_name="Recovery User",
        password_hash=hash_password("password123"),
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    product = Product(
        name="Oak Bench",
        code="BNC-900",
        available_count=20,
        critical_low_stock_amount=5,
        created_by=user.id,
    )
    db_session.add(product)
    db_session.commit()
    db_session.refresh(product)

    class _DownSession:
        def execute(self, *_args: object, **_kwargs: object) -> None:
            raise OperationalError("SELECT 1", {}, Exception("connection refused"))

        def get(self, *_args: object, **_kwargs: object) -> None:
            raise OperationalError("SELECT", {}, Exception("connection refused"))

        def query(self, *_args: object, **_kwargs: object) -> None:
            raise OperationalError("SELECT", {}, Exception("connection refused"))

    def _override_down_db() -> Generator[_DownSession, None, None]:
        yield _DownSession()

    def _override_healthy_db() -> Generator[Session, None, None]:
        yield db_session

    client = TestClient(app)
    client.cookies.set(SESSION_COOKIE_NAME, create_session_token(user.id))

    try:
        # 1. Simulate PostgreSQL outage
        app.dependency_overrides[get_db] = _override_down_db
        assert client.get("/ready").status_code == 503
        down_stock_resp = client.post(
            f"/products/{product.id}/stock",
            data={"operation": "remove", "amount": "5"},
        )
        assert down_stock_resp.status_code == 503
        assert "Database is temporarily unavailable" in down_stock_resp.json()["detail"]

        # 2. Simulate PostgreSQL restart / recovery
        app.dependency_overrides[get_db] = _override_healthy_db
        assert client.get("/ready").status_code == 200
        ok_stock_resp = client.post(
            f"/products/{product.id}/stock",
            data={"operation": "remove", "amount": "5"},
            follow_redirects=False,
        )
        assert ok_stock_resp.status_code == 303
        db_session.refresh(product)
        assert product.available_count == 15
    finally:
        app.dependency_overrides.clear()


def test_backup_and_restore_preserves_original_state(tmp_path: Path) -> None:
    """Verify backup snapshot restores data after post-backup modifications."""
    db_file = tmp_path / "shelfwatch.db"
    backup_file = tmp_path / "shelfwatch.db.bak"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with session_local() as db:
        user = User(
            username="backup_admin",
            display_name="Backup Admin",
            password_hash=hash_password("password123"),
        )
        db.add(user)
        db.flush()
        product = Product(
            name="Cedar Table",
            code="TBL-777",
            available_count=30,
            critical_low_stock_amount=5,
            created_by=user.id,
        )
        db.add(product)
        db.commit()
        product_id = product.id
        user_id = user.id

    engine.dispose()

    # 1. Dump / snapshot database
    shutil.copy2(db_file, backup_file)

    # 2. Modify data after backup
    engine_after = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    session_after = sessionmaker(bind=engine_after, autoflush=False, autocommit=False)
    with session_after() as db:
        prod = db.get(Product, product_id)
        assert prod is not None
        prod.available_count = 3
        db.add(StockMovement(product_id=product_id, amount=-27, created_by=user_id))
        db.commit()
    engine_after.dispose()

    # 3. Restore database from backup
    shutil.copy2(backup_file, db_file)

    # 4. Verify original state is restored
    engine_restored = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    session_restored = sessionmaker(bind=engine_restored, autoflush=False, autocommit=False)
    with session_restored() as db:
        restored_prod = db.get(Product, product_id)
        assert restored_prod is not None
        assert restored_prod.available_count == 30
        assert db.query(StockMovement).count() == 0
    engine_restored.dispose()
