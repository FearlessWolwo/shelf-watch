import csv
import io
from datetime import date

from fastapi import FastAPI, Response
from pydantic import BaseModel


class StatisticsRow(BaseModel):
    """Single product-day row in a statistics export."""

    date: date
    product_name: str
    product_code: str
    added_amount: int
    removed_amount: int


class StatisticsExportRequest(BaseModel):
    """Payload sent to the file microservice to generate a spreadsheet."""

    from_date: date
    to_date: date
    rows: list[StatisticsRow]


def create_file_service_app() -> FastAPI:
    """Create and configure the file microservice FastAPI application."""
    application = FastAPI(title="ShelfWatch File Service")

    @application.get("/health")
    def healthcheck() -> dict[str, str]:
        return {"status": "ok"}

    @application.post("/export/statistics")
    def export_statistics(payload: StatisticsExportRequest) -> Response:
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["Date", "Product Name", "Product Code", "Added Amount", "Removed Amount"])
        for row in payload.rows:
            writer.writerow([
                row.date.isoformat(),
                row.product_name,
                row.product_code,
                row.added_amount,
                row.removed_amount,
            ])

        from_str = payload.from_date.isoformat()
        to_str = payload.to_date.isoformat()
        filename = f"statistics_{from_str}_to_{to_str}.csv"
        return Response(
            content=buffer.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    return application


app = create_file_service_app()
