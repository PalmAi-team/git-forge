"""Account credentials and expiring bearer/Git credentials."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
import sqlite3

from .config import Settings
from .database import connect

PASSWORD_ITERATIONS = 310_000
SESSION_DAYS = 30


@dataclass(frozen=True)
class User:
    id: int
    username: str
    created_at: str


@dataclass(frozen=True)
class AuthenticatedUser(User):
    token_hash: str


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _encode_time(value: datetime) -> str:
    return value.isoformat(timespec="seconds")


def _password_digest(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )


def _new_session(connection: sqlite3.Connection, user_id: int) -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
    now = _now()
    expires_at = _encode_time(now + timedelta(days=SESSION_DAYS))
    connection.execute(
        "INSERT INTO sessions(token_hash, user_id, expires_at, created_at) "
        "VALUES (?, ?, ?, ?)",
        (token_hash, user_id, expires_at, _encode_time(now)),
    )
    return token, expires_at


def register(
    settings: Settings, username: str, password: str
) -> tuple[User, str, str]:
    salt = secrets.token_bytes(16)
    digest = _password_digest(password, salt)
    created_at = _encode_time(_now())
    with connect(settings.database_path) as connection:
        cursor = connection.execute(
            "INSERT INTO users(username, password_salt, password_hash, created_at) "
            "VALUES (?, ?, ?, ?)",
            (username, salt, digest, created_at),
        )
        user = User(cursor.lastrowid, username, created_at)
        token, expires_at = _new_session(connection, user.id)
    return user, token, expires_at


def login(
    settings: Settings, username: str, password: str
) -> tuple[User, str, str] | None:
    with connect(settings.database_path) as connection:
        row = connection.execute(
            "SELECT id, username, password_salt, password_hash, created_at "
            "FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        if row is None:
            _password_digest(password, b"\0" * 16)
            return None
        candidate = _password_digest(password, row["password_salt"])
        if not hmac.compare_digest(candidate, row["password_hash"]):
            return None
        user = User(row["id"], row["username"], row["created_at"])
        token, expires_at = _new_session(connection, user.id)
    return user, token, expires_at


def authenticate_token(settings: Settings, token: str) -> AuthenticatedUser | None:
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    with connect(settings.database_path) as connection:
        row = connection.execute(
            """
            SELECT users.id, users.username, users.created_at, sessions.token_hash
            FROM sessions JOIN users ON users.id = sessions.user_id
            WHERE sessions.token_hash = ? AND sessions.expires_at > ?
            """,
            (token_hash, _encode_time(_now())),
        ).fetchone()
    if row is None:
        return None
    return AuthenticatedUser(
        row["id"], row["username"], row["created_at"], row["token_hash"]
    )


def authenticate_git_token(
    settings: Settings, username: str, token: str
) -> AuthenticatedUser | None:
    user = authenticate_token(settings, token)
    if user is None or not hmac.compare_digest(
        user.username.casefold(), username.casefold()
    ):
        return None
    return user


def revoke_token(settings: Settings, token_hash: str) -> None:
    with connect(settings.database_path) as connection:
        connection.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
