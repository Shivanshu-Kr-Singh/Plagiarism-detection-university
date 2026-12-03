"""Identity comes from the token, and every object is checked against the caller's courses."""

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from api import access
from api.app import app
from api.database import get_db
from api.security import create_access_token

# user_id -> role: 1, 2 instructors; 4, 5 TAs; 7, 8 students; 3 admin
INSTRUCTORS = {1: 10, 2: 20}  # user_id -> instructor_id
TAS = {4: 40, 5: 50}  # user_id -> ta_id
STUDENTS = {7: 70, 8: 80}  # user_id -> student_id
OFFERINGS = {100: 10, 200: 20}  # offering_id -> instructor_id
TA_ASSIGNMENTS = {(40, 100): 1, (50, 200): 2}  # (ta_id, offering_id) -> ta_assignment_id
ENROLLMENTS = {(70, 100): 11, (80, 200): 12}  # (student_id, offering_id) -> enrollment_id
ASSIGNMENTS = {1: 100, 2: 200}  # assignment_id -> offering_id
SUBMISSIONS = {5: (1, "/data/a.py"), 6: (2, "/data/b.py")}  # submission_id -> (assignment_id, path)


class FakeCursor:
    def __init__(self):
        self.row = None

    def execute(self, sql, params=()):
        sql = " ".join(sql.split())
        found = False
        if sql.startswith("SELECT 1 AS ok FROM courseoffering o JOIN instructor i"):
            offering, user = params
            found = INSTRUCTORS.get(user) is not None and OFFERINGS.get(offering) == INSTRUCTORS[user]
        elif sql.startswith("SELECT 1 AS ok FROM ta_assignment a JOIN teachingassistant t"):
            offering, user = params
            found = (TAS.get(user), offering) in TA_ASSIGNMENTS
        elif sql.startswith("SELECT 1 AS ok FROM enrollment e JOIN student s"):
            offering, user = params
            found = (STUDENTS.get(user), offering) in ENROLLMENTS
        elif sql.startswith("SELECT offering_id FROM assignment WHERE"):
            self.row = {"offering_id": ASSIGNMENTS[params[0]]} if params[0] in ASSIGNMENTS else None
            return
        elif sql.startswith("SELECT a.offering_id FROM submission s JOIN assignment a") and "submission_id" in sql:
            sub = SUBMISSIONS.get(params[0])
            self.row = {"offering_id": ASSIGNMENTS[sub[0]]} if sub else None
            return
        elif sql.startswith("SELECT file_path FROM submission WHERE submission_id"):
            sub = SUBMISSIONS.get(params[0])
            self.row = {"file_path": sub[1]} if sub else None
            return
        elif sql.startswith("SELECT offering_id FROM enrollment WHERE"):
            by_id = {v: k[1] for k, v in ENROLLMENTS.items()}
            self.row = {"offering_id": by_id[params[0]]} if params[0] in by_id else None
            return
        elif sql.startswith("SELECT offering_id FROM ta_assignment WHERE"):
            by_id = {v: k[1] for k, v in TA_ASSIGNMENTS.items()}
            self.row = {"offering_id": by_id[params[0]]} if params[0] in by_id else None
            return
        elif sql.startswith("SELECT instructor_id FROM instructor WHERE user_id"):
            self.row = {"instructor_id": INSTRUCTORS[params[0]]} if params[0] in INSTRUCTORS else None
            return
        elif sql.startswith("SELECT o.offering_id as id"):
            self.row = None
            self._all = [{"id": o} for o, i in OFFERINGS.items() if i == params[0]]
            return
        else:
            raise AssertionError(f"Unexpected SQL: {sql}")
        self.row = {"ok": 1} if found else None

    def fetchone(self):
        return self.row

    def fetchall(self):
        return getattr(self, "_all", [])

    def close(self):
        pass


class FakeConn:
    commits = 0

    def cursor(self, dictionary=False):
        return FakeCursor()

    def commit(self):
        FakeConn.commits += 1

    def rollback(self):
        pass


def user(role, user_id):
    return {"user_id": user_id, "username": "u", "role": role}


class TestActingUserId:
    def test_uses_the_token_when_nothing_is_requested(self):
        assert access.acting_user_id(user("TA", 4)) == 4

    def test_accepts_a_matching_request(self):
        assert access.acting_user_id(user("Student", 7), 7) == 7

    def test_rejects_someone_elses_id(self):
        with pytest.raises(HTTPException) as exc:
            access.acting_user_id(user("Student", 7), 8)
        assert exc.value.status_code == 403

    def test_admin_may_act_for_others_but_must_name_them(self):
        assert access.acting_user_id(user("Admin", 3), 7) == 7
        with pytest.raises(HTTPException) as exc:
            access.acting_user_id(user("Admin", 3), None)
        assert exc.value.status_code == 400


class TestOfferingAccess:
    @pytest.mark.parametrize(
        ("role", "user_id", "offering", "expected"),
        [
            ("Instructor", 1, 100, True), ("Instructor", 1, 200, False), ("Instructor", 2, 200, True),
            ("TA", 4, 100, True), ("TA", 4, 200, False),
            ("Student", 7, 100, True), ("Student", 7, 200, False),
            ("Admin", 3, 100, True), ("Admin", 3, 999, True),
            ("Unknown", 9, 100, False),
        ],
    )  # fmt: skip
    def test_matrix(self, role, user_id, offering, expected):
        assert access.has_offering_access(FakeConn(), user(role, user_id), offering) is expected

    def test_denial_is_a_403(self):
        with pytest.raises(HTTPException) as exc:
            access.require_offering_access(FakeConn(), user("Instructor", 1), 200)
        assert exc.value.status_code == 403

    def test_unknown_objects_are_404(self):
        for call, key in [
            (access.require_assignment_access, 99), (access.require_submission_access, 99),
            (access.require_enrollment_access, 99), (access.require_ta_assignment_access, 99),
        ]:  # fmt: skip
            with pytest.raises(HTTPException) as exc:
                call(FakeConn(), user("Admin", 3), key)
            assert exc.value.status_code == 404

    def test_object_checks_follow_the_course(self):
        conn = FakeConn()
        access.require_assignment_access(conn, user("Instructor", 1), 1)
        access.require_submission_access(conn, user("TA", 4), 5)
        access.require_enrollment_access(conn, user("Instructor", 2), 12)
        access.require_ta_assignment_access(conn, user("Instructor", 1), 1)
        with pytest.raises(HTTPException):
            access.require_submission_access(conn, user("TA", 4), 6)
        with pytest.raises(HTTPException):
            access.require_enrollment_access(conn, user("Instructor", 1), 12)

    def test_lookups_end_their_implicit_transaction(self):
        FakeConn.commits = 0
        access.has_offering_access(FakeConn(), user("TA", 4), 100)
        assert FakeConn.commits == 1  # otherwise db.start_transaction() would fail afterwards


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = lambda: FakeConn()
    yield TestClient(app)
    app.dependency_overrides.clear()


def auth(role, user_id):
    return {"Authorization": f"Bearer {create_access_token(user_id, 'u', role)}"}


class TestRoutes:
    def test_instructor_cannot_read_another_instructors_course(self, client):
        assert client.get("/api/instructor/assignments/200", headers=auth("Instructor", 1)).status_code == 403
        assert client.get("/api/instructor/submissions/2", headers=auth("Instructor", 1)).status_code == 403
        assert client.get("/api/instructor/similarity-reports/2", headers=auth("Instructor", 1)).status_code == 403
        assert client.get("/api/instructor/report/5/6", headers=auth("Instructor", 1)).status_code == 403

    def test_instructor_cannot_modify_or_assign_in_another_course(self, client):
        h = auth("Instructor", 1)
        assert client.put("/api/instructor/modify-assignment/2", json={"title": "x"}, headers=h).status_code == 403
        assert client.post("/api/instructor/create-assignment", headers=h,
                           json={"offering_id": 200, "title": "t", "deadline": "2030-01-01"}).status_code == 403  # fmt: skip
        assert client.post("/api/instructor/assign-ta", headers=h,
                           json={"offering_id": 200, "ta_id": 40, "group_no": "A"}).status_code == 403  # fmt: skip
        assert client.put("/api/instructor/assign-student-group", headers=h,
                          json={"enrollment_id": 12, "group_no": 1}).status_code == 403  # fmt: skip
        assert client.put("/api/instructor/assign-ta-group", headers=h,
                          json={"ta_assignment_id": 2, "group_no": 1}).status_code == 403  # fmt: skip

    def test_user_id_must_match_the_token(self, client):
        assert client.get("/api/instructor/courses?user_id=2", headers=auth("Instructor", 1)).status_code == 403
        assert client.get("/api/ta/courses?user_id=5", headers=auth("TA", 4)).status_code == 403
        assert client.get("/api/student/courses/registered?student_id=8", headers=auth("Student", 7)).status_code == 403
        assert client.get("/api/student/courses/available?student_id=8", headers=auth("Student", 7)).status_code == 403
        assert client.get("/api/instructor/enrolled-students?user_id=2", headers=auth("Instructor", 1)).status_code == 403

    def test_user_id_can_be_left_out(self, client):
        res = client.get("/api/instructor/courses", headers=auth("Instructor", 1))
        assert res.status_code == 200
        assert res.json() == {"courses": [{"id": 100}]}
        assert client.get("/api/instructor/courses?user_id=1", headers=auth("Instructor", 1)).status_code == 200

    def test_admin_must_name_the_user(self, client):
        assert client.get("/api/instructor/courses", headers=auth("Admin", 3)).status_code == 400
        assert client.get("/api/instructor/courses?user_id=2", headers=auth("Admin", 3)).json() == {"courses": [{"id": 200}]}

    def test_ta_is_limited_to_assigned_courses(self, client):
        h = auth("TA", 4)
        assert client.get("/api/ta/assignments/200", headers=h).status_code == 403
        assert client.get("/api/ta/submissions/2", headers=h).status_code == 403
        assert client.get("/api/ta/similarity-reports/2", headers=h).status_code == 403
        assert client.get("/api/ta/report/6/6", headers=h).status_code == 403
        assert client.post("/api/ta/grade-submission", headers=h, json={"submission_id": 6, "score": 90}).status_code == 403
        assert client.get("/api/ta/submission-file/6", headers=h).status_code == 403
        assert client.post("/api/ta/txn/acquire-lock/6", headers=h).status_code == 403
        assert client.post("/api/ta/debug/run-ml/6", headers=h).status_code == 403

    def test_grade_on_an_unknown_submission_is_404(self, client):
        res = client.post("/api/ta/grade-submission", headers=auth("TA", 4), json={"submission_id": 99, "score": 1})
        assert res.status_code == 404

    def test_student_cannot_see_other_courses_or_submit_to_them(self, client):
        h = auth("Student", 7)
        assert client.get("/api/student/assignments/200", headers=h).status_code == 403
        res = client.post("/api/student/submit", headers=h, data={"assignment_id": 2, "student_id": 7},
                          files={"file": ("a.py", b"x = 1")})  # fmt: skip
        assert res.status_code == 403
        res = client.post("/api/student/submit", headers=h, data={"assignment_id": 1, "student_id": 8},
                          files={"file": ("a.py", b"x = 1")})  # fmt: skip
        assert res.status_code == 403

    def test_enroll_ignores_a_spoofed_user_id(self, client):
        res = client.post("/api/student/enroll", headers=auth("Student", 7), json={"course_id": 1, "user_id": 8})
        assert res.status_code == 403


class TestSubmissionFile:
    @pytest.fixture
    def uploads(self, tmp_path, monkeypatch):
        monkeypatch.setattr("api.settings.UPLOAD_DIR", tmp_path)
        return tmp_path

    def serve(self, monkeypatch, path, role="TA", user_id=4, submission_id=5):
        monkeypatch.setitem(SUBMISSIONS, 5, (1, str(path)))
        app.dependency_overrides[get_db] = lambda: FakeConn()
        try:
            return TestClient(app).get(f"/api/ta/submission-file/{submission_id}", headers=auth(role, user_id))
        finally:
            app.dependency_overrides.clear()

    def test_text_is_shown_in_the_browser(self, uploads, monkeypatch):
        (uploads / "paper.txt").write_text("Hello, World!")
        res = self.serve(monkeypatch, uploads / "paper.txt")
        assert res.status_code == 200
        assert res.text == "Hello, World!"
        assert res.headers["content-type"].startswith("text/plain")
        assert res.headers["content-disposition"].startswith("inline")

    def test_code_is_shown_as_plain_text_and_word_files_download(self, uploads, monkeypatch):
        (uploads / "a.py").write_text("print(1)")
        (uploads / "r.docx").write_bytes(b"PK\x03\x04")
        assert self.serve(monkeypatch, uploads / "a.py").headers["content-type"].startswith("text/plain")
        res = self.serve(monkeypatch, uploads / "r.docx")
        assert res.headers["content-disposition"].startswith("attachment")

    def test_pdf_opens_inline(self, uploads, monkeypatch):
        (uploads / "r.pdf").write_bytes(b"%PDF-1.4")
        res = self.serve(monkeypatch, uploads / "r.pdf")
        assert res.headers["content-type"] == "application/pdf"
        assert res.headers["content-disposition"].startswith("inline")

    def test_files_outside_the_upload_folder_are_never_served(self, uploads, tmp_path_factory, monkeypatch):
        secret = tmp_path_factory.mktemp("elsewhere") / "secret.txt"
        secret.write_text("do not leak")
        assert self.serve(monkeypatch, secret).status_code == 404
        assert self.serve(monkeypatch, uploads / ".." / secret.parent.name / "secret.txt").status_code == 404

    def test_missing_file_and_unknown_submission(self, uploads, monkeypatch):
        assert self.serve(monkeypatch, uploads / "gone.txt").status_code == 404
        assert self.serve(monkeypatch, uploads / "x.txt", submission_id=404).status_code == 404

    def test_other_courses_and_students_are_refused(self, uploads, monkeypatch):
        (uploads / "paper.txt").write_text("private")
        assert self.serve(monkeypatch, uploads / "paper.txt", role="TA", user_id=5).status_code == 403
        assert self.serve(monkeypatch, uploads / "paper.txt", role="Instructor", user_id=2).status_code == 403
        assert self.serve(monkeypatch, uploads / "paper.txt", role="Student", user_id=7).status_code == 403
        assert self.serve(monkeypatch, uploads / "paper.txt", role="Instructor", user_id=1).status_code == 200
        assert self.serve(monkeypatch, uploads / "paper.txt", role="Admin", user_id=3).status_code == 200
