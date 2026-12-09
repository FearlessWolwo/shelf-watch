from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user
from app.core.templates import templates
from app.db.session import get_db
from app.models.alert import Alert
from app.models.user import User

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_class=HTMLResponse)
def list_alerts(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> HTMLResponse:
    """List all active alerts; clicking an alert searches for that product."""
    alerts = (
        db.query(Alert)
        .options(joinedload(Alert.product), joinedload(Alert.creator))
        .filter(Alert.is_active.is_(True))
        .order_by(Alert.created_at.desc())
        .all()
    )
    return templates.TemplateResponse(
        request,
        "alerts/list.html",
        {"current_user": current_user, "alerts": alerts},
    )
