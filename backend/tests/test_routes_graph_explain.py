"""Graph and explain endpoints against an in-memory fake database."""

from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from api.app import app
from api.database import get_db
from api.security import create_access_token
from core.engine import PlagiarismEngine

T = datetime(2026, 4, 18, 9, 0)
OUTSIDER = 99  # a user who teaches nothing in these courses

SUBMISSIONS = [
    {"submission_id": 1, "assignment_id": 5, "submitted_at": datetime(2026, 4, 18, 9, 0), "file_path": "", "student_name": "Asha"},
    {"submission_id": 2, "assignment_id": 5, "submitted_at": datetime(2026, 4, 18, 11, 0), "file_path": "", "student_name": "Ben"},
    {"submission_id": 3, "assignment_id": 5, "submitted_at": datetime(2026, 4, 18, 12, 0), "file_path": "", "student_name": "Chen"},
    {"submission_id": 4, "assignment_id": 5, "submitted_at": datetime(2026, 4, 18, 10, 0), "file_path": "", "student_name": "Dev"},
    {"submission_id": 9, "assignment_id": 6, "submitted_at": T, "file_path": "", "student_name": "Other"},
]  # fmt: skip
REPORTS = [  # (new, old, percent)
    {"new_submission_id": 2, "old_submission_id": 1, "similarity_percentage": 95},
    {"new_submission_id": 3, "old_submission_id": 1, "similarity_percentage": 88},
    {"new_submission_id": 3, "old_submission_id": 2, "similarity_percentage": 70},
    {"new_submission_id": 4, "old_submission_id": 1, "similarity_percentage": 12},
]


class FakeCursor:
    def __init__(self):
        self._rows = []

    def execute(self, sql, params=()):
        sql = " ".join(sql.split())
        if "FROM submission s JOIN student st" in sql and "WHERE s.submission_id" in sql:
            row = next((r for r in SUBMISSIONS if r["submission_id"] == params[0]), None)
            self._rows = [{**row, "roll_number": "R1", "is_late": 0}] if row else []
        elif "FROM similarityreport r JOIN submission other" in sql:
            self._rows = [
                {"submission_id": 3, "student_name": "Chen", "similarity_percentage": 88},
                {"submission_id": 2, "student_name": "Ben", "similarity_percentage": 95},
            ]
        elif "FROM submission s JOIN student st" in sql:
            self._rows = [r for r in SUBMISSIONS if r["assignment_id"] == params[0]]
        elif "FROM similarityreport r JOIN submission s" in sql:
            self._rows = REPORTS if params[0] == 5 else []
        elif sql.startswith("SELECT submission_id, assignment_id, file_path FROM submission WHERE submission_id IN"):
            self._rows = [r for r in SUBMISSIONS if r["submission_id"] in params]
        elif sql.startswith("SELECT offering_id FROM assignment WHERE"):
            self._rows = [{"offering_id": 1}] if params[0] in (5, 6) else []
        elif sql.startswith("SELECT a.offering_id FROM submission s JOIN assignment a"):
            self._rows = [{"offering_id": 1}] if any(r["submission_id"] == params[0] for r in SUBMISSIONS) else []
        elif sql.startswith("SELECT 1 AS ok"):
            offering, user_id = params
            self._rows = [] if user_id == OUTSIDER else [{"ok": 1}]
        else:
            raise AssertionError(f"Unexpected SQL: {sql}")

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return self._rows

    def close(self):
        pass


class FakeConn:
    def cursor(self, dictionary=False):
        return FakeCursor()

    def commit(self):
        pass


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = lambda: FakeConn()
    yield TestClient(app)
    app.dependency_overrides.clear()


def auth(role="Instructor", user_id=1):
    return {"Authorization": f"Bearer {create_access_token(user_id, 'u', role)}"}


class TestNetwork:
    def test_returns_nodes_and_colour_coded_edges(self, client):
        body = client.get("/api/graph/assignment/5/network", headers=auth()).json()

        assert body["assignment_id"] == 5
        assert {n["id"] for n in body["nodes"]} == {1, 2, 3, 4}
        node = next(n for n in body["nodes"] if n["id"] == 1)
        assert node["student_name"] == "Asha"
        assert node["submitted_at"] == "2026-04-18T09:00:00"
        assert node["similarity_score"] == 0.95
        assert {"community_id", "submission_id"} <= set(node)

        edges = {(e["source"], e["target"]): e for e in body["edges"]}
        assert len(edges) == 3  # the 12% pair is below the 0.4 threshold
        high = next(e for e in body["edges"] if e["weight"] == 0.95)
        medium_edge = next(e for e in body["edges"] if e["weight"] == 0.7)
        assert (high["severity"], high["color"]) == ("HIGH", "#dc2626")
        assert medium_edge["severity"] == "HIGH"  # 0.7 >= 0.6

    def test_threshold_parameter_controls_the_edges(self, client):
        body = client.get("/api/graph/assignment/5/network?threshold=0.9", headers=auth()).json()
        assert len(body["edges"]) == 1

    def test_invalid_threshold_is_rejected(self, client):
        assert client.get("/api/graph/assignment/5/network?threshold=2", headers=auth()).status_code == 422


class TestCollusion:
    def test_finds_the_group_source_and_copy_chain(self, client):
        body = client.get("/api/graph/assignment/5/collusion", headers=auth()).json()

        assert body["total_submissions"] == 4 and body["source"] == "stored_reports"
        assert len(body["communities"]) == 1
        group = body["communities"][0]
        assert group["members"] == [1, 2, 3]
        assert group["source_submission_id"] == 1
        assert group["source_submitted_at"] == "2026-04-18T09:00:00"
        assert len(group["copy_chain"]) == 2
        assert all(link["from"] in (1, 2) for link in group["copy_chain"])
        assert group["risk_level"] == "HIGH"
        assert body["graph"]["edges"]

    def test_recompute_runs_the_engine(self, client):
        engine = MagicMock()
        engine.compare_assignment_batch.return_value = MagicMock(
            all_results=[MagicMock(submission_id_a=1, submission_id_b=2, overall_similarity=0.9)]
        )
        with patch("api.services._get_engine", return_value=engine):
            body = client.get("/api/graph/assignment/5/collusion?recompute=true", headers=auth()).json()
        assert body["source"] == "recomputed"
        assert body["communities"][0]["members"] == [1, 2]
        engine.compare_assignment_batch.assert_called_once()


class TestCourseScope:
    @pytest.mark.parametrize("path", ["/api/graph/assignment/5/network", "/api/graph/assignment/5/collusion"])
    def test_instructor_of_another_course_is_forbidden(self, client, path):
        assert client.get(path, headers=auth("Instructor", OUTSIDER)).status_code == 403
        assert client.get(path, headers=auth("TA", OUTSIDER)).status_code == 403
        assert client.get(path, headers=auth("Admin", OUTSIDER)).status_code == 200

    def test_unknown_assignment_is_404(self, client):
        assert client.get("/api/graph/assignment/404/network", headers=auth()).status_code == 404

    def test_explain_is_scoped_to_the_course(self, client):
        body = {"submission_id_a": 1, "submission_id_b": 2}
        assert client.post("/api/explain/compare", headers=auth("TA", OUTSIDER), json=body).status_code == 403


class TestAccess:
    @pytest.mark.parametrize("path", ["/api/graph/assignment/5/network", "/api/graph/assignment/5/collusion"])
    def test_students_are_forbidden_and_anonymous_users_rejected(self, client, path):
        assert client.get(path, headers=auth("Student")).status_code == 403
        assert client.get(path).status_code == 401

    def test_ta_and_admin_are_allowed(self, client):
        for role in ("TA", "Admin"):
            assert client.get("/api/graph/assignment/5/network", headers=auth(role)).status_code == 200


class TestExplainEndpoint:
    @pytest.fixture
    def engine(self, tmp_path):
        a = tmp_path / "a.py"
        b = tmp_path / "b.py"
        a.write_text("def f(x):\n    return x * 2\n\nprint(f(3))\n")
        b.write_text("def g(y):\n    return y * 2\n\nprint(g(3))\n")
        SUBMISSIONS[0]["file_path"], SUBMISSIONS[1]["file_path"] = str(a), str(b)
        semantic = MagicMock(calculate_semantic_similarity=lambda x, y: 0.9)
        return PlagiarismEngine(semantic_comp=semantic)

    def test_returns_the_explanation(self, client, engine):
        with patch("api.services._get_engine", return_value=engine):
            res = client.post(
                "/api/explain/compare", headers=auth("TA"), json={"submission_id_a": 1, "submission_id_b": 2}
            )
        assert res.status_code == 200
        body = res.json()
        assert body["dominant_signal"] in {"EXACT_COPY", "STRUCTURAL_COPY", "PARAPHRASE", "MIXED"}
        assert body["feature_contributions"]["fingerprint_match"]["value"] == 1.0
        assert body["explanation_text"]

    def test_validation_errors(self, client, engine):
        post = lambda a, b: client.post(  # noqa: E731
            "/api/explain/compare", headers=auth(), json={"submission_id_a": a, "submission_id_b": b}
        )
        assert post(1, 1).status_code == 400
        assert post(1, 404).status_code == 404
        assert post(1, 9).status_code == 400  # different assignments

    def test_unreadable_file_is_a_422(self, client, engine, tmp_path):
        SUBMISSIONS[1]["file_path"] = str(tmp_path / "missing.py")
        with patch("api.services._get_engine", return_value=engine):
            res = client.post(
                "/api/explain/compare", headers=auth(), json={"submission_id_a": 1, "submission_id_b": 2}
            )
        assert res.status_code == 422

    def test_students_cannot_use_it(self, client):
        res = client.post(
            "/api/explain/compare", headers=auth("Student"), json={"submission_id_a": 1, "submission_id_b": 2}
        )
        assert res.status_code == 403


class TestSubmissionView:
    @pytest.fixture
    def uploads(self, tmp_path, monkeypatch):
        monkeypatch.setattr("api.settings.UPLOAD_DIR", tmp_path)
        paper = tmp_path / "5_1.txt"
        paper.write_text("Title of the Paper\n\nAbstract\nThis Is Mixed-Case text, with punctuation.\n")
        SUBMISSIONS[0]["file_path"] = str(paper)
        return tmp_path

    def test_returns_the_paper_readably_and_the_closest_matches(self, client, uploads):
        body = client.get("/api/graph/submission/1", headers=auth()).json()

        assert body["student_name"] == "Asha"
        assert body["roll_number"] == "R1"
        assert body["file_name"] == "5_1.txt" and body["file_type"] == ".txt"
        assert body["content_error"] is None
        assert "This Is Mixed-Case text, with punctuation." in body["content"]  # not lowercased or stripped
        assert [m["student_name"] for m in body["matches"]] == ["Chen", "Ben"]
        assert body["matches"][0]["similarity"] == 0.88

    def test_files_outside_the_upload_folder_are_never_read(self, client, uploads, tmp_path_factory):
        outside = tmp_path_factory.mktemp("elsewhere") / "secret.txt"
        outside.write_text("do not leak")
        SUBMISSIONS[0]["file_path"] = str(outside)
        body = client.get("/api/graph/submission/1", headers=auth()).json()
        assert body["content"] is None
        assert "no longer available" in body["content_error"]

    def test_a_missing_file_is_reported_not_an_error(self, client, uploads):
        SUBMISSIONS[0]["file_path"] = str(uploads / "gone.txt")
        res = client.get("/api/graph/submission/1", headers=auth())
        assert res.status_code == 200 and res.json()["content"] is None

    def test_scope_and_unknown_ids(self, client, uploads):
        assert client.get("/api/graph/submission/1", headers=auth("Instructor", OUTSIDER)).status_code == 403
        assert client.get("/api/graph/submission/1", headers=auth("Student")).status_code == 403
        assert client.get("/api/graph/submission/404", headers=auth()).status_code == 404
