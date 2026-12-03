"""Read-only demo mode and single-container website serving."""

import importlib

import pytest
from fastapi.testclient import TestClient

from api import frontend, settings
from api.app import app
from api.database import get_db
from api.security import create_access_token


def auth(role="Admin"):
    return {"Authorization": f"Bearer {create_access_token(1, 'u', role)}"}


class FakeConn:
    def cursor(self, dictionary=False):
        raise AssertionError("no database access expected")

    def commit(self):
        pass


@pytest.fixture
def demo(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    app.dependency_overrides[get_db] = lambda: FakeConn()
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


class TestReadOnlyDemo:
    @pytest.mark.parametrize(
        ("method", "path"),
        [
            ("post", "/api/admin/create-user"),
            ("put", "/api/admin/change-user-password"),
            ("post", "/api/instructor/create-assignment"),
            ("put", "/api/instructor/modify-assignment/1"),
            ("post", "/api/ta/grade-submission"),
            ("post", "/api/student/submit"),
            ("post", "/api/student/enroll"),
            ("put", "/api/change-password"),
            ("delete", "/api/anything"),
            ("post", "/api/tools/run-query"),
        ],
    )
    def test_every_write_is_refused_with_a_clear_message(self, demo, method, path):
        res = demo.request(method.upper(), path, headers=auth())
        assert res.status_code == 403
        assert "read-only demo" in res.json()["detail"]

    def test_reads_are_not_affected(self, demo):
        assert demo.get("/health").status_code == 200
        assert demo.get("/api/graph/assignment/1/network").status_code == 401  # normal auth, not the demo block

    def test_login_and_explain_remain_available(self, demo):
        # these reach their real handlers (and fail on the empty fake DB / validation), not the demo block
        assert demo.post("/api/login", json={"username": "x", "password": "y"}).status_code != 403
        assert demo.post("/api/explain/compare", headers=auth("TA"), json={"submission_id_a": 1, "submission_id_b": 1}).status_code == 400

    def test_writes_work_when_demo_mode_is_off(self, monkeypatch):
        monkeypatch.setattr(settings, "DEMO_MODE", False)
        res = TestClient(app).post("/api/admin/create-user", headers=auth("Student"), json={})
        assert res.status_code == 403
        assert "read-only demo" not in res.json()["detail"]  # refused by role, not by the demo switch


@pytest.fixture
def site(tmp_path):
    (tmp_path / "static" / "js").mkdir(parents=True)
    (tmp_path / "index.html").write_text("<html>app</html>")
    (tmp_path / "static" / "js" / "main.js").write_text("console.log(1)")
    (tmp_path / "favicon.ico").write_bytes(b"ico")
    from fastapi import FastAPI

    api = FastAPI()

    @api.get("/api/ping")
    def ping():
        return {"ok": True}

    assert frontend.mount_frontend(api, tmp_path)
    return TestClient(api)


class TestServingTheWebsite:
    def test_root_and_client_side_routes_return_the_app(self, site):
        for path in ("/", "/login", "/instructor", "/student/anything/deep"):
            res = site.get(path)
            assert res.status_code == 200 and res.text == "<html>app</html>"

    def test_real_files_are_served_as_they_are(self, site):
        assert site.get("/static/js/main.js").text == "console.log(1)"
        assert site.get("/favicon.ico").content == b"ico"

    def test_api_routes_win_and_unknown_api_paths_stay_404(self, site):
        assert site.get("/api/ping").json() == {"ok": True}
        assert site.get("/api/does-not-exist").status_code == 404
        assert site.get("/api").status_code == 404

    def test_files_outside_the_build_folder_are_not_reachable(self, site, tmp_path):
        (tmp_path.parent / "secret.txt").write_text("secret")
        res = site.get("/..%2fsecret.txt")
        assert "secret" not in res.text or res.text == "<html>app</html>"
        assert site.get("/%2e%2e/secret.txt").text != "secret"

    def test_a_folder_without_a_build_is_not_mounted(self, tmp_path):
        from fastapi import FastAPI

        assert frontend.mount_frontend(FastAPI(), tmp_path) is False


def test_website_is_only_served_when_configured():
    importlib.reload(settings)
    assert settings.FRONTEND_DIR == ""
