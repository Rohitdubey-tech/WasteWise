"""Demo accounts created on first start (local development only).

Each password can be overridden with an environment variable. Change or
remove these accounts before exposing the app to anyone else.
"""
from __future__ import annotations

import os

from sqlalchemy import func, select

from app.database.session import SessionLocal
from app.models import User

DEMO_USERS = [
    {"email": "admin@wastewise.local", "name": "Asha Admin", "role": "admin", "truck_id": None,
     "password": os.getenv("DEMO_ADMIN_PASSWORD", "admin-wastewise")},
    {"email": "planner@wastewise.local", "name": "Priya Planner", "role": "planner", "truck_id": None,
     "password": os.getenv("DEMO_PLANNER_PASSWORD", "planner-wastewise")},
    {"email": "driver1@wastewise.local", "name": "Dev Driver (Truck 1)", "role": "driver", "truck_id": 1,
     "password": os.getenv("DEMO_DRIVER_PASSWORD", "driver-wastewise")},
    {"email": "driver2@wastewise.local", "name": "Divya Driver (Truck 2)", "role": "driver", "truck_id": 2,
     "password": os.getenv("DEMO_DRIVER_PASSWORD", "driver-wastewise")},
]


def seed_users_if_empty() -> bool:
    from app.security import hash_password

    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(User)):
            return False
        for u in DEMO_USERS:
            db.add(User(email=u["email"], name=u["name"], role=u["role"], truck_id=u["truck_id"],
                        password_hash=hash_password(u["password"])))
        db.commit()
    return True
