import base64
import hashlib
import hmac
import os
import re
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.db.session import create_database_engine

EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


class AuthenticationError(Exception):
    pass


class RegistrationError(Exception):
    pass


class LoginRateLimitError(Exception):
    pass


MAX_FAILED_LOGINS = 5
FAILED_LOGIN_WINDOW_MINUTES = 15


@dataclass(frozen=True)
class AuthenticatedActor:
    id: UUID
    email: str
    role: str


def _hash_password(password: str, salt: bytes | None = None) -> str:
    effective_salt = salt or os.urandom(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=effective_salt, n=2**14, r=8, p=1)
    return "scrypt$" + base64.urlsafe_b64encode(effective_salt).decode("ascii") + "$" + base64.urlsafe_b64encode(digest).decode("ascii")


def _verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, salt_value, digest_value = encoded.split("$", 2)
        if algorithm != "scrypt":
            return False
        candidate = _hash_password(password, base64.urlsafe_b64decode(salt_value.encode("ascii")))
        return hmac.compare_digest(candidate, encoded)
    except (ValueError, UnicodeError):
        return False


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


_DUMMY_HASH = _hash_password(secrets.token_urlsafe(16))


class AuthService:
    async def register(self, email: str, password: str) -> tuple[AuthenticatedActor, str]:
        normalized_email = email.strip().casefold()
        if not EMAIL_PATTERN.fullmatch(normalized_email):
            raise RegistrationError("A valid email address is required")
        engine = create_database_engine()
        try:
            async with engine.begin() as connection:
                try:
                    row = (await connection.execute(text("""
                        INSERT INTO users (email, password_hash) VALUES (:email, :password_hash)
                        RETURNING id, email, role
                    """), {"email": normalized_email, "password_hash": _hash_password(password)})).one()
                except IntegrityError as error:
                    raise RegistrationError("An account already exists for this email") from error
                actor = AuthenticatedActor(id=row[0], email=row[1], role=row[2])
                token = await self._create_session(connection, actor.id)
        finally:
            await engine.dispose()
        return actor, token

    async def login(self, email: str, password: str) -> tuple[AuthenticatedActor, str]:
        normalized_email = email.strip().casefold()
        email_hash = hashlib.sha256(normalized_email.encode("utf-8")).hexdigest()
        engine = create_database_engine()
        actor: AuthenticatedActor | None = None
        token = ""
        try:
            async with engine.begin() as connection:
                failures = (await connection.execute(text("""
                    SELECT COUNT(*) FROM login_attempts
                    WHERE email_hash = :email_hash
                      AND attempted_at > NOW() - make_interval(mins => :window)
                """), {"email_hash": email_hash, "window": FAILED_LOGIN_WINDOW_MINUTES})).scalar_one()
                if failures >= MAX_FAILED_LOGINS:
                    raise LoginRateLimitError()
                row = (await connection.execute(text("""
                    SELECT id, email, password_hash, role FROM users
                    WHERE email = :email AND disabled_at IS NULL
                """), {"email": normalized_email})).one_or_none()
                # Verify against a dummy hash for unknown accounts so timing does not reveal them.
                password_ok = _verify_password(password, row[2] if row is not None else _DUMMY_HASH)
                if row is None or not password_ok:
                    # Recorded inside the transaction, which must commit before the error is raised.
                    await connection.execute(
                        text("INSERT INTO login_attempts (email_hash) VALUES (:email_hash)"),
                        {"email_hash": email_hash},
                    )
                else:
                    await connection.execute(
                        text("DELETE FROM login_attempts WHERE email_hash = :email_hash"),
                        {"email_hash": email_hash},
                    )
                    actor = AuthenticatedActor(id=row[0], email=row[1], role=row[3])
                    token = await self._create_session(connection, actor.id)
        finally:
            await engine.dispose()
        if actor is None:
            raise AuthenticationError("Invalid email or password")
        return actor, token

    async def actor_for_token(self, token: str) -> AuthenticatedActor:
        engine = create_database_engine()
        try:
            async with engine.connect() as connection:
                row = (await connection.execute(text("""
                    SELECT users.id, users.email, users.role
                    FROM user_sessions JOIN users ON users.id = user_sessions.user_id
                    WHERE user_sessions.token_hash = :token_hash
                      AND user_sessions.revoked_at IS NULL
                      AND user_sessions.expires_at > NOW()
                      AND users.disabled_at IS NULL
                """), {"token_hash": _token_hash(token)})).one_or_none()
        finally:
            await engine.dispose()
        if row is None:
            raise AuthenticationError("Invalid or expired session")
        return AuthenticatedActor(id=row[0], email=row[1], role=row[2])

    async def revoke(self, token: str) -> None:
        engine = create_database_engine()
        try:
            async with engine.begin() as connection:
                await connection.execute(text("""
                    UPDATE user_sessions SET revoked_at = NOW()
                    WHERE token_hash = :token_hash AND revoked_at IS NULL
                """), {"token_hash": _token_hash(token)})
        finally:
            await engine.dispose()

    async def _create_session(self, connection, user_id: UUID) -> str:
        token = secrets.token_urlsafe(32)
        expires_at = datetime.now(UTC) + timedelta(days=get_settings().auth_session_days)
        await connection.execute(text("""
            INSERT INTO user_sessions (user_id, token_hash, expires_at)
            VALUES (:user_id, :token_hash, :expires_at)
        """), {"user_id": user_id, "token_hash": _token_hash(token), "expires_at": expires_at})
        return token