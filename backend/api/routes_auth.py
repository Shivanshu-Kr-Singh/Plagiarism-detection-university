import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from mysql.connector import Error, MySQLConnection

from .database import get_db
from .schemas import ChangePasswordRequest, LoginResponse, UserLogin
from .security import (
    create_access_token,
    get_current_user,
    hash_password,
    needs_rehash,
    verify_password,
)

logger = logging.getLogger(__name__)
router = APIRouter()

# Verified against when the username does not exist, so the response time does
# not reveal which usernames are registered.
_DUMMY_HASH = "$2b$12$g0u5kVzffmXSiV8ziKLIPO6pbgaNaLcRN/W/ZXtH0Uoo89nyM4L7."


@router.post("/login", response_model=LoginResponse)
def login(user_credentials: UserLogin, db: MySQLConnection = Depends(get_db)) -> LoginResponse:
    """Authenticate a user and return a JWT plus the user's ID and role.

    Passwords are verified against a bcrypt hash. Accounts created before
    hashing was introduced still hold plaintext; they are accepted once and
    transparently upgraded to bcrypt on that successful login.
    """
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT user_id, role, password_hash FROM useraccount WHERE username = %s",
            (user_credentials.username,),
        )
        user = cursor.fetchone()

        stored = user["password_hash"] if user else _DUMMY_HASH
        password_ok = verify_password(user_credentials.password, stored)
        if not user or not password_ok:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if needs_rehash(user["password_hash"]):
            try:
                cursor.execute(
                    "UPDATE useraccount SET password_hash = %s WHERE user_id = %s",
                    (hash_password(user_credentials.password), user["user_id"]),
                )
                db.commit()
                logger.info("Upgraded legacy password for user_id=%s to bcrypt", user["user_id"])
            except (Error, ValueError):
                db.rollback()
                logger.exception("Could not upgrade password hash for user_id=%s", user["user_id"])

        token = create_access_token(user["user_id"], user_credentials.username, user["role"])
        return LoginResponse(
            message="Login successful",
            user_id=user["user_id"],
            role=user["role"],
            access_token=token,
        )
    except HTTPException:
        raise
    except Error:
        logger.exception("Database error during login")
        raise HTTPException(status_code=500, detail="Login failed due to a server error") from None
    finally:
        cursor.close()


@router.put("/change-password")
def change_password(
    req: ChangePasswordRequest,
    db: MySQLConnection = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, str]:
    """Let a signed-in user change their own password.

    The current password must be supplied, and ``req.user_id`` must match the
    authenticated user, so one user cannot change another's password.
    """
    if req.user_id != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="You can only change your own password.")

    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT password_hash FROM useraccount WHERE user_id = %s", (req.user_id,))
        row = cursor.fetchone()
        if not row or not verify_password(req.current_password, row["password_hash"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Current password is incorrect.",
            )

        cursor.execute(
            "UPDATE useraccount SET password_hash = %s WHERE user_id = %s",
            (hash_password(req.new_password), req.user_id),
        )
        db.commit()
        return {"message": "Password updated successfully."}
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    except Error:
        db.rollback()
        logger.exception("Database error during password change")
        raise HTTPException(status_code=500, detail="Failed to update password.") from None
    finally:
        cursor.close()
