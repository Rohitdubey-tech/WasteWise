from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import User
from app.config import REGISTRATION_ENABLED
from app.schemas.schemas import LoginIn, RegisterIn, TokenOut, UserOut
from app.security import ANY_USER, create_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(func.lower(User.email) == payload.email.strip().lower()))
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password.")
    if user.status == "pending":
        raise HTTPException(403, "Your account is waiting for an administrator to approve it.")
    return {"access_token": create_token(user), "user": user}


@router.post("/register", status_code=201)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    """Request an account. It can sign in once an admin approves it."""
    if not REGISTRATION_ENABLED:
        raise HTTPException(403, "Registration is turned off. Ask an administrator for an account.")
    email = payload.email.strip().lower()
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        # Same answer whether or not the email exists, so the form can't be used to probe accounts.
        return {"status": "pending", "message": "Request received. An administrator will review it."}
    db.add(User(email=email, name=payload.name.strip(), role=payload.requested_role, status="pending",
                password_hash=hash_password(payload.password)))
    db.commit()
    return {"status": "pending", "message": "Request received. An administrator will review it."}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(ANY_USER)):
    return user
