from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user
from app.core.templates import templates
from app.db.session import get_db
from app.models.alert import Alert, AlertType
from app.models.product import Product
from app.models.user import User

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_class=HTMLResponse)
def list_alerts(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> HTMLResponse:
    """List active alerts targeted to the current user."""
    alerts = (
        db.query(Alert)
        .join(Alert.product)
        .options(joinedload(Alert.product), joinedload(Alert.creator))
        .filter(
            Alert.is_active.is_(True),
            or_(
                and_(
                    Alert.alert_type == AlertType.CRITICAL_LOW,
                    Product.created_by == current_user.id,
                ),
                and_(
                    Alert.alert_type == AlertType.RECENTLY_RESTOCKED,
                    Alert.created_by != current_user.id,
                ),
            ),
        )
        .order_by(Alert.created_at.desc())
        .all()
    )
    return templates.TemplateResponse(
        request,
        "alerts/list.html",
        {"current_user": current_user, "alerts": alerts},
    )
