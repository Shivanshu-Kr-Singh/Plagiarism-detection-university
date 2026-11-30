import time

import jwt
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from api import security, settings


def _creds(token: str) -> HTTPAuthorizationCredentials:
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


class TestPasswords:
    def test_hash_is_bcrypt_and_verifies(self):
        hashed = security.hash_password("correct horse")
        assert hashed.startswith("$2b$")
        assert security.verify_password("correct horse", hashed)
        assert not security.verify_password("wrong", hashed)

    def test_same_password_gets_different_salts(self):
        assert security.hash_password("pw123456") != security.hash_password("pw123456")

    def test_legacy_plaintext_still_verifies_and_is_flagged_for_upgrade(self):
        assert security.verify_password("hash_daksh", "hash_daksh")
        assert not security.verify_password("nope", "hash_daksh")
        assert security.needs_rehash("hash_daksh")
        assert not security.needs_rehash(security.hash_password("abcdefgh"))

    def test_overlong_password_is_rejected(self):
        with pytest.raises(ValueError):
            security.hash_password("x" * 73)
        assert not security.verify_password("x" * 73, security.hash_password("short-one"))


class TestTokens:
    def test_round_trip(self):
        token = security.create_access_token(7, "alice", "TA")
        user = security.get_current_user(_creds(token))
        assert user == {"user_id": 7, "username": "alice", "role": "TA"}

    def test_missing_token_is_401(self):
        with pytest.raises(HTTPException) as exc:
            security.get_current_user(None)
        assert exc.value.status_code == 401

    def test_tampered_token_is_401(self):
        forged = jwt.encode({"sub": "1", "role": "Admin", "exp": time.time() + 60}, "wrong-key-wrong-key-wrong-key-123", "HS256")
        with pytest.raises(HTTPException) as exc:
            security.get_current_user(_creds(forged))
        assert exc.value.status_code == 401

    def test_expired_token_is_401(self):
        expired = jwt.encode(
            {"sub": "1", "role": "Admin", "exp": int(time.time()) - 10},
            settings.get_jwt_secret(),
            settings.JWT_ALGORITHM,
        )
        with pytest.raises(HTTPException) as exc:
            security.get_current_user(_creds(expired))
        assert exc.value.status_code == 401

    def test_none_algorithm_is_rejected(self):
        unsigned = jwt.encode({"sub": "1", "role": "Admin"}, None, algorithm="none")
        with pytest.raises(HTTPException):
            security.get_current_user(_creds(unsigned))


class TestRoleGuard:
    def test_allowed_role_passes_case_insensitively(self):
        guard = security.require_roles("Admin", "Instructor")
        user = {"user_id": 1, "username": "x", "role": "instructor"}
        assert guard(user) == user

    def test_other_role_gets_403(self):
        guard = security.require_roles("Admin")
        with pytest.raises(HTTPException) as exc:
            guard({"user_id": 1, "username": "x", "role": "Student"})
        assert exc.value.status_code == 403
