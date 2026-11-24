import time

import bcrypt
from fastapi import HTTPException, Request, status

from .db import SessionLocal, User

_failures: dict[str, list[float]] = {}
WINDOW, MAX_FAILS = 300, 5


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


_DUMMY_HASH = hash_password("not-a-real-password")


def is_locked_out(ip: str) -> bool:
    now = time.time()
    _failures[ip] = [t for t in _failures.get(ip, []) if now - t < WINDOW]
    return len(_failures[ip]) >= MAX_FAILS


def record_failure(ip: str):
    _failures.setdefault(ip, []).append(time.time())


def authenticate(username: str, password: str) -> User | None:
    with SessionLocal() as db:
        user = db.query(User).filter_by(username=username).first()
    ok = verify_password(password, user.password_hash if user else _DUMMY_HASH)
    return user if (user and ok) else None


def current_user(request: Request) -> User:
    """Dependency for API routes: 401 unless logged in."""
    user_id = request.session.get("user_id")
    if user_id is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Login required")
    with SessionLocal() as db:
        user = db.get(User, user_id)
    if user is None:
        request.session.clear()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Login required")
    return user