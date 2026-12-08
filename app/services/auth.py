import base64
import hashlib
import hmac
import re

import bcrypt
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.user import User

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9]{3,}$")
SESSION_COOKIE_NAME = "shelfwatch_session"


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def validate_registration_fields(
    username: str,
    display_name: str,
    password: str,
) -> dict[str, str]:
    """Validate registration form inputs and return field-keyed error messages."""
    errors: dict[str, str] = {}
    if not USERNAME_PATTERN.fullmatch(username):
        errors["username"] = "Username must be at least 3 alphanumeric characters."

    english_letters = sum(1 for ch in display_name if ch.isascii() and ch.isalpha())
    if english_letters < 3 or len(display_name.strip()) < 3:
        errors["display_name"] = (
            "Display name must contain at least 3 characters from the English alphabet."
        )

    if len(password) < 6:
        errors["password"] = "Password must be at least 6 characters long."

    return errors


def create_session_token(user_id: int) -> str:
    """Create an HMAC-SHA256 signed session token for the given user ID."""
    secret = get_settings().secret_key.encode("utf-8")
    payload = str(user_id).encode("utf-8")
    sig = hmac.new(secret, payload, hashlib.sha256).digest()
    token = base64.urlsafe_b64encode(payload).decode("ascii")
    sig_b64 = base64.urlsafe_b64encode(sig).decode("ascii")
    return f"{token}.{sig_b64}"


def parse_session_token(token: str) -> int | None:
    """Verify an HMAC-SHA256 signed session token and return the user ID, or None."""
    if "." not in token:
        return None
    payload_b64, sig_b64 = token.split(".", 1)
    try:
        payload = base64.urlsafe_b64decode(payload_b64.encode("ascii"))
        sig = base64.urlsafe_b64decode(sig_b64.encode("ascii"))
    except Exception:
        return None

    secret = get_settings().secret_key.encode("utf-8")
    expected_sig = hmac.new(secret, payload, hashlib.sha256).digest()
    if not hmac.compare_digest(sig, expected_sig):
        return None

    try:
        return int(payload.decode("utf-8"))
    except ValueError:
        return None


def authenticate_user(db: Session, username: str, password: str) -> User | None:
    """Return the User if credentials are valid, otherwise None."""
    user = db.query(User).filter(User.username == username).first()
    if user is None or not verify_password(password, user.password_hash):
        return None
    return user
