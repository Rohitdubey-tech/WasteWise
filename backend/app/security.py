"""Password hashing, access tokens and role checks."""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import AUTH_ENABLED, BACKEND_DIR, SECRET_KEY, TOKEN_HOURS
from app.database.session import get_db
from app.models import User

ALGORITHM = "HS256"
_bearer = HTTPBearer(auto_error=False)


def _secret() -> str:
    """Signing key: WASTEWISE_SECRET, else a random key kept in backend/.wastewise_secret."""
    if SECRET_KEY:
        if len(SECRET_KEY) < 32:
            raise RuntimeError("WASTEWISE_SECRET must be at least 32 characters (try `openssl rand -hex 32`).")
        return SECRET_KEY
    path = BACKEND_DIR / ".wastewise_secret"
    if not path.exists():
        path.write_text(secrets.token_urlsafe(48))
        path.chmod(0o600)
    return path.read_text().strip()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False


def create_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user.id), "role": user.role, "iat": now, "exp": now + timedelta(hours=TOKEN_HOURS)}
    return jwt.encode(payload, _secret(), algorithm=ALGORITHM)


class _AnonymousAdmin:
    """Stand-in user when AUTH_ENABLED=false (local experiments only)."""

    id = 0
    email = "local@wastewise"
    name = "Local admin"
    role = "admin"
    truck_id = None
    is_active = True


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer), db: Session = Depends(get_db)
) -> User:
    if not AUTH_ENABLED:
        return _AnonymousAdmin()  # type: ignore[return-value]
    unauthorized = HTTPException(
        status.HTTP_401_UNAUTHORIZED, "Not signed in or session expired.", headers={"WWW-Authenticate": "Bearer"}
    )
    if creds is None:
        raise unauthorized
    try:
        payload = jwt.decode(creds.credentials, _secret(), algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        raise unauthorized
    user = db.get(User, int(payload["sub"]))
    if user is None or not user.is_active or user.status != "active":
        raise unauthorized
    return user


def require_roles(*roles: str):
    def check(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"This needs one of these roles: {', '.join(roles)}.")
        return user

    return check


ANY_USER = require_roles("admin", "planner", "driver")
STAFF = require_roles("admin", "planner")
ADMIN = require_roles("admin")
