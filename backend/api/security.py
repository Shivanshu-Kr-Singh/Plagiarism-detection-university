"""Password hashing (bcrypt), JWT issuing and role-based access control."""

import hmac
import logging
import time
from collections.abc import Callable
from typing import Any

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import settings

logger = logging.getLogger(__name__)

_bearer = HTTPBearer(auto_error=False)
_BCRYPT_PREFIXES = ("$2a$", "$2b$", "$2y$")
BCRYPT_MAX_BYTES = 72


def hash_password(password: str) -> str:
    """Hash a password with bcrypt and a fresh random salt.

    Args:
        password: The plaintext password.

    Returns:
        A 60-character bcrypt hash string.

    Raises:
        ValueError: If the password exceeds bcrypt's 72-byte limit.
    """
    raw = password.encode("utf-8")
    if len(raw) > BCRYPT_MAX_BYTES:
        raise ValueError(f"Password must be at most {BCRYPT_MAX_BYTES} bytes")
    return bcrypt.hashpw(raw, bcrypt.gensalt(rounds=settings.BCRYPT_ROUNDS)).decode("ascii")


def is_hashed(stored: str) -> bool:
    """Return True if ``stored`` looks like a bcrypt hash."""
    return stored.startswith(_BCRYPT_PREFIXES)


def verify_password(password: str, stored: str) -> bool:
    """Check a password against a stored value in constant time.

    Rows created before bcrypt was introduced still hold plaintext. Those are
    compared in constant time too, and the caller should re-hash them on a
    successful login (see :func:`needs_rehash`).

    Args:
        password: Candidate plaintext password.
        stored: Value of ``useraccount.password_hash``.

    Returns:
        True if the password matches.
    """
    raw = password.encode("utf-8")
    if is_hashed(stored):
        if len(raw) > BCRYPT_MAX_BYTES:
            return False
        try:
            return bcrypt.checkpw(raw, stored.encode("ascii"))
        except ValueError:
            logger.error("Malformed bcrypt hash in database")
            return False
    return hmac.compare_digest(raw, stored.encode("utf-8"))


def needs_rehash(stored: str) -> bool:
    """True for legacy plaintext values that should be upgraded to bcrypt."""
    return not is_hashed(stored)


def create_access_token(user_id: int, username: str, role: str) -> str:
    """Issue a signed, expiring JWT.

    Args:
        user_id: Primary key of the user.
        username: Login name.
        role: One of ``Admin``, ``Instructor``, ``TA``, ``Student``.

    Returns:
        The encoded token.
    """
    now = int(time.time())
    payload = {
        "sub": str(user_id),
        "username": username,
        "role": role,
        "iat": now,
        "exp": now + settings.JWT_EXPIRE_MINUTES * 60,
    }
    return jwt.encode(payload, settings.get_jwt_secret(), algorithm=settings.JWT_ALGORITHM)


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> dict[str, Any]:
    """FastAPI dependency: validate the bearer token and return its claims.

    Raises:
        HTTPException: 401 if the token is missing, expired or invalid.
    """
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if creds is None:
        raise unauthorized
    try:
        claims = jwt.decode(
            creds.credentials, settings.get_jwt_secret(), algorithms=[settings.JWT_ALGORITHM]
        )
    except jwt.PyJWTError:
        raise unauthorized from None
    return {
        "user_id": int(claims["sub"]),
        "username": claims.get("username", ""),
        "role": claims["role"],
    }


def require_roles(*allowed: str) -> Callable[..., dict[str, Any]]:
    """Build a dependency that only admits users holding one of ``allowed`` roles.

    Args:
        *allowed: Role names, compared case-insensitively.

    Returns:
        A FastAPI dependency returning the current user's claims.
    """
    allowed_lower = {role.lower() for role in allowed}

    def checker(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        if user["role"].lower() not in allowed_lower:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource",
            )
        return user

    return checker
