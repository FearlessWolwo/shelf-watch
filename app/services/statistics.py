from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

import httpx
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.models.statistics import Statistics, StatisticsProduct
from app.models.stock_movement import StockMovement


def _is_statistics_missing(entry: Statistics | None, target_date: date) -> bool:
    """Return True if statistics for target_date do not exist or were built on/before that day."""
    if entry is None:
        return True
    return entry.created_at.date() <= target_date


def rebuild_missing_statistics(
    db: Session,
    from_date: date,
    to_date: date,
    now: datetime | None = None,
) -> None:
    """Rebuild Statistics and StatisticsProduct rows for missing days in [from_date, to_date]."""
    current_time = now or datetime.now(UTC)
    day = from_date
    while day <= to_date:
        existing = db.query(Statistics).filter(Statistics.date == day).first()
        if _is_statistics_missing(existing, day):
            start_dt = datetime.combine(day, time.min, tzinfo=UTC)
            end_dt = start_dt + timedelta(days=1)
            movements = (
                db.query(StockMovement)
                .filter(StockMovement.created_at >= start_dt, StockMovement.created_at < end_dt)
                .all()
            )

            totals: dict[int, tuple[int, int]] = defaultdict(lambda: (0, 0))
            for movement in movements:
                added, removed = totals[movement.product_id]
                if movement.amount > 0:
                    totals[movement.product_id] = (added + movement.amount, removed)
                else:
                    totals[movement.product_id] = (added, removed + abs(movement.amount))

            if existing is None:
                existing = Statistics(date=day, created_at=current_time)
                db.add(existing)
                db.flush()
            else:
                existing.created_at = current_time
                db.query(StatisticsProduct).filter(
                    StatisticsProduct.statistics_id == existing.id
                ).delete()

            for product_id, (added, removed) in totals.items():
                db.add(
                    StatisticsProduct(
                        statistics_id=existing.id,
                        product_id=product_id,
                        added_amount=added,
                        removed_amount=removed,
                    )
                )

        day += timedelta(days=1)

    db.commit()


def build_export_payload(db: Session, from_date: date, to_date: date) -> dict[str, Any]:
    """Collect aggregated statistics rows for [from_date, to_date] for the file service."""
    stats_entries = (
        db.query(Statistics)
        .options(joinedload(Statistics.products).joinedload(StatisticsProduct.product))
        .filter(Statistics.date >= from_date, Statistics.date <= to_date)
        .order_by(Statistics.date.asc())
        .all()
    )

    rows: list[dict[str, Any]] = []
    for stat in stats_entries:
        for item in sorted(stat.products, key=lambda sp: sp.product.code):
            rows.append({
                "date": stat.date.isoformat(),
                "product_name": item.product.name,
                "product_code": item.product.code,
                "added_amount": item.added_amount,
                "removed_amount": item.removed_amount,
            })

    return {
        "from_date": from_date.isoformat(),
        "to_date": to_date.isoformat(),
        "rows": rows,
    }


def request_spreadsheet_from_file_service(
    payload: dict[str, Any],
    http_client: httpx.Client | None = None,
) -> httpx.Response:
    """Send aggregated statistics to the file microservice and return its response."""
    if http_client is not None:
        resp = http_client.post("/export/statistics", json=payload)
        resp.raise_for_status()
        return resp

    base_url = get_settings().file_service_url.rstrip("/")
    with httpx.Client(base_url=base_url, timeout=15.0) as client:
        resp = client.post("/export/statistics", json=payload)
        resp.raise_for_status()
        return resp
