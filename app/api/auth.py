from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request, Response, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.core.deps import get_current_user_optional
from app.core.templates import templates
from app.db.session import get_db
from app.models.user import User
from app.services.auth import (
    SESSION_COOKIE_NAME,
    authenticate_user,
    create_session_token,
    hash_password,
    validate_registration_fields,
)

router = APIRouter(tags=["auth"])


@router.get("/", response_class=HTMLResponse)
def root(
    current_user: Annotated[User | None, Depends(get_current_user_optional)],
) -> RedirectResponse:
    """Redirect authenticated users to products and guests to login."""
    target = "/products" if current_user is not None else "/login"
    return RedirectResponse(url=target, status_code=status.HTTP_303_SEE_OTHER)


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request) -> HTMLResponse:
    """Render the user registration page."""
    return templates.TemplateResponse(
        request,
        "auth/register.html",
        {"errors": {}, "form": {"username": "", "display_name": ""}},
    )


@router.post("/register", response_class=HTMLResponse)
def register_submit(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    username: Annotated[str, Form()] = "",
    display_name: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
) -> Response:
    """Validate and register a new user account."""
    username_clean = username.strip()
    display_name_clean = display_name.strip()
    errors = validate_registration_fields(username_clean, display_name_clean, password)

    if "username" not in errors:
        existing = db.query(User).filter(User.username == username_clean).first()
        if existing is not None:
            errors["username"] = "Username is already taken."

    if errors:
        return templates.TemplateResponse(
            request,
            "auth/register.html",
            {
                "errors": errors,
                "form": {"username": username, "display_name": display_name},
            },
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    user = User(
        username=username_clean,
        display_name=display_name_clean,
        password_hash=hash_password(password),
    )
    db.add(user)
    db.commit()
    return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request) -> HTMLResponse:
    """Render the login page."""
    return templates.TemplateResponse(
        request,
        "auth/login.html",
        {"errors": {}, "form": {"username": ""}},
    )


@router.post("/login", response_class=HTMLResponse)
def login_submit(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    username: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
) -> Response:
    """Authenticate a user and set the session cookie."""
    username_clean = username.strip()
    errors: dict[str, str] = {}
    if not username_clean:
        errors["username"] = "Username is required."
    if not password:
        errors["password"] = "Password is required."

    user = None
    if not errors:
        user = authenticate_user(db, username_clean, password)
        if user is None:
            errors["general"] = "Invalid username or password."

    if errors or user is None:
        return templates.TemplateResponse(
            request,
            "auth/login.html",
            {"errors": errors, "form": {"username": username}},
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    response = RedirectResponse(url="/products", status_code=status.HTTP_303_SEE_OTHER)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=create_session_token(user.id),
        httponly=True,
        samesite="lax",
    )
    return response


@router.post("/logout")
def logout() -> RedirectResponse:
    """Clear the session cookie and redirect to login."""
    response = RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    response.delete_cookie(key=SESSION_COOKIE_NAME)
    return response
