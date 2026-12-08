from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.user import User
from app.services.auth import SESSION_COOKIE_NAME, parse_session_token


class UnauthenticatedError(HTTPException):
    """Raised when a route requires an authenticated user."""

    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_303_SEE_OTHER,
            headers={"Location": "/login"},
        )


def get_current_user_optional(
    db: Annotated[Session, Depends(get_db)],
    session_token: Annotated[str | None, Cookie(alias=SESSION_COOKIE_NAME)] = None,
) -> User | None:
    """Return the authenticated User from the session cookie, or None."""
    if not session_token:
        return None
    user_id = parse_session_token(session_token)
    if user_id is None:
        return None
    return db.get(User, user_id)


def get_current_user(
    user: Annotated[User | None, Depends(get_current_user_optional)],
) -> User:
    """Require an authenticated user, redirecting to /login otherwise."""
    if user is None:
        raise UnauthenticatedError()
    return user
