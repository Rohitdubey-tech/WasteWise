from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import User
from app import config
from app.schemas.schemas import DemoLoginIn, LoginIn, RegisterIn, TokenOut, UserOut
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
    """Create an account.

    In "open" mode the account is active at once and the response signs the
    person in. In "approval" mode it waits for an admin.
    """
    mode = config.REGISTRATION_MODE
    if mode == "off":
        raise HTTPException(403, "Registration is turned off. Ask an administrator for an account.")
    email = payload.email.strip().lower()
    exists = db.scalar(select(User).where(func.lower(User.email) == email))
    if mode == "approval":
        if not exists:
            db.add(User(email=email, name=payload.name.strip(), role=payload.requested_role, status="pending",
                        password_hash=hash_password(payload.password)))
            db.commit()
        # Same answer whether or not the email exists, so the form can't be used to probe accounts.
        return {"status": "pending", "message": "Request received. An administrator will review it."}

    if exists:
        raise HTTPException(409, "An account with this email already exists. Sign in instead.")
    user = User(email=email, name=payload.name.strip(), role=payload.requested_role, status="active",
                password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"status": "active", "access_token": create_token(user), "token_type": "bearer",
            "user": UserOut.model_validate(user)}


@router.post("/demo", response_model=TokenOut)
def demo_login(payload: DemoLoginIn, db: Session = Depends(get_db)):
    """Sign in as a seeded demo account without its password (when DEMO_LOGIN is on)."""
    from app.database.seed_users import DEMO_USERS

    if not config.DEMO_LOGIN:
        raise HTTPException(403, "Demo sign-in is turned off.")
    email = next(u["email"] for u in DEMO_USERS if u["role"] == payload.role)
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active or user.status != "active":
        raise HTTPException(404, "That demo account isn't available.")
    return {"access_token": create_token(user), "user": user}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(ANY_USER)):
    return user
