import os
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

import app.db  # noqa: F401  (loads .env first)

SECRET_KEY = os.environ["SECRET_KEY"]  # stop at startup if it is missing
ALGORITHM = "HS256"
TOKEN_DAYS = 7

password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_hasher.verify(password, password_hash)


def create_token(user_id: str) -> str:
    expires = datetime.now(timezone.utc) + timedelta(days=TOKEN_DAYS)
    return jwt.encode({"sub": user_id, "exp": expires}, SECRET_KEY, ALGORITHM)


def read_token(token: str) -> str | None:
    """Return the user id, or None if the token is fake or expired."""
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])["sub"]
    except (jwt.InvalidTokenError, KeyError):
        return None