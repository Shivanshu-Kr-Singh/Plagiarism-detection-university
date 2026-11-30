"""Login / change-password routes against an in-memory fake database."""

import pytest
from fastapi.testclient import TestClient

from api.app import app
from api.database import get_db
from api.security import create_access_token, hash_password, is_hashed


class FakeCursor:
    def __init__(self, users: dict[str, dict]):
        self.users = users
        self._row = None

    def execute(self, sql: str, params: tuple = ()):
        sql = " ".join(sql.split())
        if sql.startswith("SELECT user_id, role, password_hash FROM useraccount WHERE username"):
            self._row = self.users.get(params[0])
        elif sql.startswith("SELECT password_hash FROM useraccount WHERE user_id"):
            self._row = next((u for u in self.users.values() if u["user_id"] == params[0]), None)
        elif sql.startswith("UPDATE useraccount SET password_hash"):
            for user in self.users.values():
                if user["user_id"] == params[1]:
                    user["password_hash"] = params[0]
        else:
            raise AssertionError(f"Unexpected SQL: {sql}")

    def fetchone(self):
        return self._row

    def close(self):
        pass


class FakeConn:
    def __init__(self, users):
        self.users = users

    def cursor(self, dictionary: bool = False):
        return FakeCursor(self.users)

    def commit(self):
        pass

    def rollback(self):
        pass


@pytest.fixture
def users():
    return {
        "alice": {"user_id": 1, "role": "Student", "password_hash": hash_password("s3cret-pass")},
        "legacy": {"user_id": 2, "role": "TA", "password_hash": "plain123"},
    }


@pytest.fixture
def client(users):
    app.dependency_overrides[get_db] = lambda: FakeConn(users)
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_login_success_returns_token_and_role(client):
    res = client.post("/api/login", json={"username": "alice", "password": "s3cret-pass"})
    assert res.status_code == 200
    body = res.json()
    assert body["role"] == "Student" and body["user_id"] == 1 and body["access_token"]


def test_wrong_password_is_401_not_500(client):
    res = client.post("/api/login", json={"username": "alice", "password": "nope"})
    assert res.status_code == 401


def test_unknown_user_is_401(client):
    assert client.post("/api/login", json={"username": "ghost", "password": "x"}).status_code == 401


def test_legacy_plaintext_password_is_upgraded_to_bcrypt_on_login(client, users):
    res = client.post("/api/login", json={"username": "legacy", "password": "plain123"})
    assert res.status_code == 200
    assert is_hashed(users["legacy"]["password_hash"])
    # and the new hash works for the next login
    assert client.post("/api/login", json={"username": "legacy", "password": "plain123"}).status_code == 200


def test_cannot_change_another_users_password(client):
    token = create_access_token(1, "alice", "Student")
    res = client.put(
        "/api/change-password",
        headers={"Authorization": f"Bearer {token}"},
        json={"user_id": 2, "current_password": "plain123", "new_password": "brand-new-pass"},
    )
    assert res.status_code == 403


def test_change_password_requires_authentication(client):
    res = client.put(
        "/api/change-password",
        json={"user_id": 1, "current_password": "s3cret-pass", "new_password": "brand-new-pass"},
    )
    assert res.status_code == 401


def test_change_own_password(client, users):
    token = create_access_token(1, "alice", "Student")
    res = client.put(
        "/api/change-password",
        headers={"Authorization": f"Bearer {token}"},
        json={"user_id": 1, "current_password": "s3cret-pass", "new_password": "brand-new-pass"},
    )
    assert res.status_code == 200
    assert client.post("/api/login", json={"username": "alice", "password": "brand-new-pass"}).status_code == 200


@pytest.mark.parametrize(
    ("role", "path", "expected"),
    [
        ("Student", "/api/admin/students", 403),
        ("TA", "/api/instructor/tas", 403),
        ("Student", "/api/ta/courses?user_id=1", 403),
        ("Instructor", "/api/student/courses/registered?student_id=1", 403),
    ],
)
def test_role_boundaries(client, role, path, expected):
    token = create_access_token(9, "x", role)
    assert client.get(path, headers={"Authorization": f"Bearer {token}"}).status_code == expected


def test_demo_tools_are_off_by_default(client, monkeypatch):
    monkeypatch.setattr("api.settings.ENABLE_DEMO_TOOLS", False)
    token = create_access_token(1, "root", "Admin")
    res = client.post("/api/tools/run-query", headers={"Authorization": f"Bearer {token}"}, json={"sql": "SELECT 1"})
    assert res.status_code == 404
