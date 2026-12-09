from datetime import date
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, Form, Request, Response, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.core.templates import templates
from app.db.session import get_db
from app.models.user import User
from app.services.statistics import (
    build_export_payload,
    rebuild_missing_statistics,
    request_spreadsheet_from_file_service,
)

router = APIRouter(prefix="/statistics", tags=["statistics"])


def get_file_service_client() -> httpx.Client | None:
    """Dependency hook allowing tests to inject a custom httpx client."""
    return None


@router.get("", response_class=HTMLResponse)
def statistics_page(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
) -> HTMLResponse:
    """Render the statistics export form."""
    return templates.TemplateResponse(
        request,
        "statistics/index.html",
        {
            "current_user": current_user,
            "errors": {},
            "form": {"from_date": "", "to_date": ""},
        },
    )


@router.post("/export", response_class=HTMLResponse)
def export_statistics(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    file_client: Annotated[httpx.Client | None, Depends(get_file_service_client)],
    from_date: Annotated[str, Form()] = "",
    to_date: Annotated[str, Form()] = "",
) -> Response:
    """Validate date range, rebuild missing statistics, and return exported spreadsheet."""
    errors: dict[str, str] = {}
    parsed_from: date | None = None
    parsed_to: date | None = None

    try:
        parsed_from = date.fromisoformat(from_date.strip())
    except ValueError:
        errors["from_date"] = "Please provide a valid start date."

    try:
        parsed_to = date.fromisoformat(to_date.strip())
    except ValueError:
        errors["to_date"] = "Please provide a valid end date."

    if parsed_from is not None and parsed_to is not None and parsed_from > parsed_to:
        errors["from_date"] = "From date cannot be after To date."

    if errors or parsed_from is None or parsed_to is None:
        return templates.TemplateResponse(
            request,
            "statistics/index.html",
            {
                "current_user": current_user,
                "errors": errors,
                "form": {"from_date": from_date, "to_date": to_date},
            },
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    rebuild_missing_statistics(db, parsed_from, parsed_to)
    payload = build_export_payload(db, parsed_from, parsed_to)

    try:
        file_resp = request_spreadsheet_from_file_service(payload, http_client=file_client)
    except httpx.HTTPError:
        return templates.TemplateResponse(
            request,
            "statistics/index.html",
            {
                "current_user": current_user,
                "errors": {"general": "File service is currently unavailable."},
                "form": {"from_date": from_date, "to_date": to_date},
            },
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    headers = {}
    if "content-disposition" in file_resp.headers:
        headers["Content-Disposition"] = file_resp.headers["content-disposition"]

    return Response(
        content=file_resp.content,
        media_type=file_resp.headers.get("content-type", "text/csv; charset=utf-8"),
        headers=headers,
    )
