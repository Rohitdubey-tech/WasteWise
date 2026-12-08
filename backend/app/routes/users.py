from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import CollectionEvent, User
from app.schemas.schemas import UserCreate, UserOut
from app.security import ADMIN, hash_password

router = APIRouter(prefix="/api/users", tags=["users"], dependencies=[Depends(ADMIN)])


@router.get("", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db)):
    return db.scalars(select(User).where(User.is_active).order_by(User.role, User.name)).all()


@router.post("", response_model=UserOut, status_code=201)
def create_user(payload: UserCreate, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise HTTPException(409, "A user with that email already exists.")
    user = User(email=email, name=payload.name.strip(), role=payload.role,
                truck_id=payload.truck_id if payload.role == "driver" else None,
                password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.delete("/{user_id}", status_code=204)
def deactivate_user(user_id: int, me: User = Depends(ADMIN), db: Session = Depends(get_db)):
    """Deactivates rather than deletes, so recorded pickups keep their author."""
    if user_id == me.id:
        raise HTTPException(400, "You can't remove your own account.")
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(404, "User not found.")
    user.is_active = False
    db.commit()
