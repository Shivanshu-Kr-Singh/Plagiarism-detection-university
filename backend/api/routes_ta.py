import os

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse, HTMLResponse
from mysql.connector import Error, MySQLConnection

from . import settings
from .access import (
    acting_user_id,
    require_assignment_access,
    require_offering_access,
    require_report_access,
    require_submission_access,
)
from .database import get_db
from .schemas import GradeResponse, GradeSubmissionRequest
from .security import get_current_user

router = APIRouter()


@router.get("/courses")
def get_ta_courses(user_id: int | None = None, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    user_id = acting_user_id(current_user, user_id)
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT ta_id FROM teachingassistant WHERE user_id = %s", (user_id,))
        ta = cursor.fetchone()
        if not ta:
            return {"courses": []}
        query = """
            SELECT o.offering_id as id, c.course_code, c.course_name as name,
                   o.section_id, ta_a.group_no
            FROM ta_assignment ta_a
            JOIN courseoffering o ON ta_a.offering_id = o.offering_id
            JOIN course c ON o.course_id = c.course_id
            WHERE ta_a.ta_id = %s
        """
        cursor.execute(query, (ta['ta_id'],))
        return {"courses": cursor.fetchall()}
    except Error as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()


@router.get("/assignments/{offering_id}")
def get_ta_assignments(offering_id: int, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    require_offering_access(db, current_user, offering_id)
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            """SELECT assignment_id as id, title, description, due_date, max_score
               FROM assignment WHERE offering_id = %s ORDER BY due_date ASC""",
            (offering_id,)
        )
        return {"assignments": cursor.fetchall()}
    except Error as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()


@router.get("/submissions/{assignment_id}")
def get_submissions(assignment_id: int, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """
    Returns all rows from the submission table for this assignment.
    Joins student name and grader name (ta/instructor who graded).
    Columns: submission_id, student_name, roll_number, submitted_at,
             file_path, is_late, score, graded_by (name of grader)
    """
    require_assignment_access(db, current_user, assignment_id)
    cursor = db.cursor(dictionary=True)
    try:
        query = """
            SELECT
                s.submission_id,
                s.student_id,
                s.assignment_id,
                s.submitted_at,
                s.file_path,
                s.is_late,
                s.score,
                s.graded_by_ta_id,
                st.name  AS student_name,
                st.roll_number,
                ua.username AS graded_by
            FROM submission s
            JOIN student st ON s.student_id = st.student_id
            LEFT JOIN teachingassistant ta ON s.graded_by_ta_id = ta.ta_id
            LEFT JOIN useraccount ua ON ta.user_id = ua.user_id
            WHERE s.assignment_id = %s
            ORDER BY s.submitted_at ASC
        """
        cursor.execute(query, (assignment_id,))
        return {"submissions": cursor.fetchall()}
    except Error as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    finally:
        cursor.close()


@router.post("/grade-submission", response_model=GradeResponse)
def grade_submission(grade_req: GradeSubmissionRequest, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """
    Grades a submission. Sets score and graded_by_ta_id.
    Row-level lock prevents two TAs grading the same submission simultaneously.
    """
    require_submission_access(db, current_user, grade_req.submission_id)
    # The grader is the caller. Only an administrator may record a grade on someone else's behalf.
    grader_user_id = grade_req.ta_user_id if current_user["role"].lower() == "admin" else current_user["user_id"]
    cursor = db.cursor(dictionary=True)
    try:
        db.start_transaction()

        # Resolve ta_user_id → ta_id if provided
        grader_ta_id = None
        if grader_user_id:
            cursor.execute("SELECT ta_id FROM teachingassistant WHERE user_id = %s", (grader_user_id,))
            ta_row = cursor.fetchone()
            if ta_row:
                grader_ta_id = ta_row['ta_id']

        try:
            cursor.execute(
                "SELECT score FROM submission WHERE submission_id = %s FOR UPDATE NOWAIT",
                (grade_req.submission_id,)
            )
            row = cursor.fetchone()
        except Error as e:
            db.rollback()
            if e.errno in (1205, 1213, 3572):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Submission is locked by another grader. Try again shortly."
                )
            raise

        if not row:
            db.rollback()
            raise HTTPException(status_code=404, detail=f"Submission {grade_req.submission_id} not found.")

        cursor.execute(
            "UPDATE submission SET score = %s, graded_by_ta_id = %s WHERE submission_id = %s",
            (grade_req.score, grader_ta_id, grade_req.submission_id)
        )
        db.commit()

        return GradeResponse(
            message="Submission graded successfully",
            submission_id=grade_req.submission_id,
            score=grade_req.score
        )

    except HTTPException:
        raise
    except Error as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Transaction failed: {str(e)}")
    finally:
        cursor.close()


@router.get("/similarity-reports/{assignment_id}")
def get_similarity_reports(assignment_id: int, threshold: float = None, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """
    Returns all similarity report rows for this assignment.
    Finds reports where EITHER submission belongs to this assignment.
    """
    require_assignment_access(db, current_user, assignment_id)
    cursor = db.cursor(dictionary=True)
    try:
        # Get all submission IDs for this assignment first
        cursor.execute(
            "SELECT submission_id FROM submission WHERE assignment_id = %s",
            (assignment_id,)
        )
        sub_ids = [r['submission_id'] for r in cursor.fetchall()]

        if not sub_ids:
            return {"reports": []}

        # Build IN clause
        placeholders = ','.join(['%s'] * len(sub_ids))
        query = f"""
            SELECT DISTINCT
                sr.report_id,
                sr.new_submission_id,
                sr.old_submission_id,
                sr.similarity_percentage,
                sr.threshold_used,
                sr.is_flagged,
                sr.compared_at,
                sr.least_id,
                sr.greatest_id,
                sn.name  AS new_student_name,
                so.name  AS old_student_name
            FROM similarityreport sr
            JOIN submission sub_new ON sr.new_submission_id = sub_new.submission_id
            JOIN submission sub_old ON sr.old_submission_id = sub_old.submission_id
            JOIN student sn ON sub_new.student_id = sn.student_id
            JOIN student so ON sub_old.student_id = so.student_id
            WHERE sr.new_submission_id IN ({placeholders})
               OR sr.old_submission_id IN ({placeholders})
            ORDER BY sr.similarity_percentage DESC
        """
        cursor.execute(query, sub_ids + sub_ids)
        rows = cursor.fetchall()

        if threshold is not None:
            for r in rows:
                r['is_flagged'] = 1 if float(r['similarity_percentage']) >= threshold else 0
                r['threshold_used'] = threshold

        return {"reports": rows}
    except Error as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()


@router.get("/report/{new_submission_id}/{old_submission_id}")
def get_plagiarism_report(new_submission_id: int, old_submission_id: int, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """
    Returns the pre-generated HTML report for this submission pair.
    Report was saved to disk when the ML check ran.
    Works for ALL pairs (flagged and clear).
    """
    require_submission_access(db, current_user, new_submission_id)
    require_submission_access(db, current_user, old_submission_id)
    import sys
    # Build expected report path
    current_dir = os.path.dirname(os.path.abspath(__file__))
    parent_dir  = os.path.dirname(current_dir)
    sys.path.insert(0, parent_dir)

    REPORTS_DIR = str(settings.REPORTS_DIR)
    report_filename = f"{new_submission_id}_{old_submission_id}.html"
    report_path = os.path.join(REPORTS_DIR, report_filename)

    # Also try reversed order (old_new)
    if not os.path.exists(report_path):
        report_path_rev = os.path.join(REPORTS_DIR, f"{old_submission_id}_{new_submission_id}.html")
        if os.path.exists(report_path_rev):
            report_path = report_path_rev

    if not os.path.exists(report_path):
        raise HTTPException(
            status_code=404,
            detail="Report not yet generated for this pair. It is created automatically when the ML check runs after submission."
        )

    try:
        with open(report_path, encoding="utf-8") as fh:
            return HTMLResponse(fh.read())
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"Could not read report: {e}")


@router.put("/save-report")
def save_report(report_id: int, threshold: float, is_flagged: int, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """
    Saves the TA/Instructor's threshold decision back to the similarityreport row.
    Uses a row lock to prevent two TAs saving conflicting thresholds simultaneously.
    """
    require_report_access(db, current_user, report_id)
    cursor = db.cursor()
    try:
        db.start_transaction()

        # Lock the report row before updating
        cursor.execute(
            "SELECT report_id FROM similarityreport WHERE report_id = %s FOR UPDATE NOWAIT",
            (report_id,)
        )
        if not cursor.fetchone():
            db.rollback()
            raise HTTPException(status_code=404, detail=f"Report {report_id} not found.")

        cursor.execute(
            "UPDATE similarityreport SET threshold_used = %s, is_flagged = %s WHERE report_id = %s",
            (threshold, is_flagged, report_id)
        )
        db.commit()
        return {"message": "Report saved successfully.", "report_id": report_id, "is_flagged": bool(is_flagged)}
    except HTTPException:
        raise
    except Error as e:
        db.rollback()
        if e.errno in (1205, 1213, 3572):
            raise HTTPException(status_code=409, detail="Report is currently being updated by another session. Try again.")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()


_TEXT_TYPES = {".txt", ".py", ".java", ".c", ".cpp", ".js", ".ts", ".go", ".rs"}
_OTHER_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


@router.get("/submission-file/{submission_id}")
def get_submission_file(
    submission_id: int,
    db: MySQLConnection = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Sends a submitted file to the browser. Text, code and PDF files open in the tab;
    Word documents download. Only files inside UPLOAD_DIR are served, and only to people
    who teach, assist in or administer the submission's course.
    """
    require_submission_access(db, current_user, submission_id)
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT file_path FROM submission WHERE submission_id = %s", (submission_id,))
        row = cursor.fetchone()
    except Error:
        raise HTTPException(status_code=500, detail="Could not look up the file.") from None
    finally:
        cursor.close()

    uploads_root = str(settings.UPLOAD_DIR.resolve())
    target = os.path.realpath(row["file_path"]) if row and row["file_path"] else ""
    if not target.startswith(uploads_root + os.sep) or not os.path.isfile(target):
        raise HTTPException(status_code=404, detail="The file is no longer available on the server.")

    ext = os.path.splitext(target)[1].lower()
    if ext in _TEXT_TYPES:
        media_type, disposition = "text/plain; charset=utf-8", "inline"
    elif ext == ".pdf":
        media_type, disposition = _OTHER_TYPES[ext], "inline"
    elif ext in _OTHER_TYPES:
        media_type, disposition = _OTHER_TYPES[ext], "attachment"
    else:
        media_type, disposition = "application/octet-stream", "attachment"
    return FileResponse(
        target, media_type=media_type, filename=os.path.basename(target), content_disposition_type=disposition
    )


# ── Debug / Manual trigger endpoints ─────────────────────────────────────────

@router.get("/debug/submissions/{assignment_id}")
def debug_submissions(assignment_id: int, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """Debug: show all submissions + similarity reports for an assignment."""
    require_assignment_access(db, current_user, assignment_id)
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT submission_id, student_id, file_path, submitted_at FROM submission WHERE assignment_id = %s",
            (assignment_id,)
        )
        subs = cursor.fetchall()

        # Check ALL reports in similarityreport table (not filtered by assignment)
        cursor.execute("SELECT COUNT(*) as total FROM similarityreport")
        total_reports = cursor.fetchone()

        # Reports for this assignment specifically
        cursor.execute(
            """SELECT sr.report_id, sr.new_submission_id, sr.old_submission_id,
                      sr.similarity_percentage, sr.is_flagged, sr.compared_at
               FROM similarityreport sr
               JOIN submission s ON sr.new_submission_id = s.submission_id
               WHERE s.assignment_id = %s""",
            (assignment_id,)
        )
        reports = cursor.fetchall()

        # Also check old_submission side
        cursor.execute(
            """SELECT sr.report_id, sr.new_submission_id, sr.old_submission_id,
                      sr.similarity_percentage, sr.is_flagged, sr.compared_at
               FROM similarityreport sr
               JOIN submission s ON sr.old_submission_id = s.submission_id
               WHERE s.assignment_id = %s""",
            (assignment_id,)
        )
        reports_old_side = cursor.fetchall()

        return {
            "assignment_id": assignment_id,
            "submission_count": len(subs),
            "submissions": subs,
            "note": "Need at least 2 submissions for the same assignment to generate a similarity report.",
            "total_reports_in_db": total_reports['total'],
            "reports_via_new_submission": len(reports),
            "reports_via_old_submission": len(reports_old_side),
            "reports": reports,
            "reports_old_side": reports_old_side,
        }
    except Error as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()


@router.post("/debug/run-ml/{submission_id}")
def manually_trigger_ml(submission_id: int, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """
    Manually trigger the ML plagiarism check for a submission.
    Runs synchronously so errors are visible immediately.
    Returns full details of what happened.
    """
    require_submission_access(db, current_user, submission_id)
    import os
    import traceback

    results = {
        "submission_id": submission_id,
        "steps": [],
        "error": None,
        "traceback": None,
    }

    try:
        # Step 1: check DB connection
        from api.database import get_db_connection
        conn = get_db_connection()
        if not conn:
            results["error"] = "DB connection failed"
            return results
        results["steps"].append("✓ DB connected")

        cursor = conn.cursor(dictionary=True)

        # Step 2: get submission
        cursor.execute("SELECT assignment_id, file_path FROM submission WHERE submission_id = %s", (submission_id,))
        sub = cursor.fetchone()
        if not sub:
            results["error"] = f"Submission {submission_id} not found in DB"
            cursor.close(); conn.close()
            return results
        results["steps"].append(f"✓ Submission found: assignment_id={sub['assignment_id']}, file={sub['file_path']}")

        # Step 3: check file exists
        file_exists = os.path.exists(sub['file_path']) if sub['file_path'] else False
        results["steps"].append(f"{'✓' if file_exists else '✗'} File on disk: {sub['file_path']} — exists={file_exists}")

        # Step 4: get other submissions
        cursor.execute(
            "SELECT submission_id, file_path FROM submission WHERE assignment_id = %s AND submission_id != %s",
            (sub['assignment_id'], submission_id)
        )
        others = cursor.fetchall()
        results["steps"].append(f"✓ Other submissions for same assignment: {len(others)} — {[o['submission_id'] for o in others]}")

        # Step 5: check dedup
        pairs_to_compare = []
        for o in others:
            cursor.execute(
                """SELECT report_id FROM similarityreport
                   WHERE (new_submission_id = %s AND old_submission_id = %s)
                      OR (new_submission_id = %s AND old_submission_id = %s)""",
                (submission_id, o['submission_id'],
                 o['submission_id'], submission_id)
            )
            existing = cursor.fetchone()
            if existing:
                results["steps"].append(f"  ⚠ Pair ({submission_id},{o['submission_id']}) already in DB as report #{existing['report_id']} — SKIPPING")
            else:
                other_exists = os.path.exists(o['file_path']) if o['file_path'] else False
                results["steps"].append(f"  → Will compare with #{o['submission_id']} (file exists={other_exists}): {o['file_path']}")
                pairs_to_compare.append(o)

        if not pairs_to_compare:
            results["steps"].append("⚠ No new pairs to compare — either all already compared or no other submissions")
            cursor.close(); conn.close()
            return results

        # Step 5.5: test a raw INSERT to see if trigger blocks it
        results["steps"].append("→ Testing raw DB INSERT (will rollback)...")
        if len(others) > 0:
            test_old_id = others[0]['submission_id']
            try:
                cursor.execute(
                    """INSERT INTO similarityreport
                       (new_submission_id, old_submission_id, similarity_percentage, threshold_used)
                       VALUES (%s, %s, %s, %s)""",
                    (submission_id, test_old_id, 99.99, 75.0)
                )
                conn.rollback()
                results["steps"].append("  ✓ Raw INSERT succeeded (rolled back) — DB is writable")
            except Exception as trigger_err:
                conn.rollback()
                err_str = str(trigger_err)
                if '1062' in err_str or 'Duplicate' in err_str:
                    results["steps"].append("  ⚠ Pair already exists (duplicate key) — will skip in loop, continuing...")
                else:
                    results["steps"].append(f"  ✗ Raw INSERT BLOCKED by trigger: {trigger_err}")
                    results["error"] = f"DB trigger blocking insert: {trigger_err}"
                    cursor.close(); conn.close()
                    return results
        results["steps"].append(f"→ Running ML on {len(pairs_to_compare)} pair(s)...")
        from api.services import _get_engine, get_reports_dir
        engine = _get_engine()

        for o in pairs_to_compare:
            if not file_exists:
                results["steps"].append("  ✗ Skipping: new file missing")
                continue
            if not os.path.exists(o['file_path']):
                results["steps"].append(f"  ✗ Skipping #{o['submission_id']}: old file missing")
                continue

            try:
                report = engine.compare_two_files(sub['file_path'], o['file_path'])
                if "error" in report:
                    results["steps"].append(f"  ✗ ML engine error: {report['error']}")
                    continue

                score_str = report.get('overall_similarity', '0%').replace('%', '')
                score = float(score_str)
                results["steps"].append(f"  ✓ ML score: {score}%")

                # Save HTML report
                reports_dir = get_reports_dir()
                report_path = os.path.join(reports_dir, f"{submission_id}_{o['submission_id']}.html")
                try:
                    from utils.visualizer import PlagiarismVisualizer
                    viz = PlagiarismVisualizer()
                    viz.generate_report(sub['file_path'], o['file_path'], report, output_path=report_path)
                    results["steps"].append(f"  ✓ HTML report saved: {report_path}")
                except Exception as ve:
                    results["steps"].append(f"  ⚠ Visualizer error (non-fatal): {ve}")

                # Insert into DB — least_id/greatest_id are GENERATED columns, don't insert them
                try:
                    cursor.execute(
                        """INSERT INTO similarityreport
                           (new_submission_id, old_submission_id, similarity_percentage, threshold_used)
                           VALUES (%s, %s, %s, %s)""",
                        (submission_id, o['submission_id'], score, 75.0)
                    )
                    conn.commit()
                    results["steps"].append("  ✓ Saved to similarityreport table")
                except Exception as dbe:
                    conn.rollback()
                    err_str = str(dbe)
                    if '1062' in err_str or 'Duplicate' in err_str:
                        results["steps"].append("  ⚠ Pair already exists in DB (duplicate) — skipped")
                    else:
                        results["steps"].append(f"  ✗ DB INSERT FAILED: {dbe}")

            except Exception as e:
                results["steps"].append(f"  ✗ Error: {e}")
                results["steps"].append(traceback.format_exc())

        cursor.close()
        conn.close()
        results["steps"].append("Done.")

    except Exception as e:
        results["error"] = str(e)
        results["traceback"] = traceback.format_exc()

    return results


# ── Transaction Demo Endpoints (Task 6) ──────────────────────────────────────
# Uses a background thread to hold a DB connection + lock open between requests.
# This is intentionally for demo purposes only.

import datetime as _dt
import threading


class _LockStore:
    """Thread-safe store for held DB transactions."""
    def __init__(self):
        self._locks: dict = {}
        self._mu = threading.Lock()

    def get(self, sid):
        with self._mu:
            return self._locks.get(sid)

    def set(self, sid, data):
        with self._mu:
            self._locks[sid] = data

    def pop(self, sid):
        with self._mu:
            return self._locks.pop(sid, None)

    def all(self):
        with self._mu:
            return list(self._locks.items())

_held = _LockStore()


@router.get("/txn/submissions/{assignment_id}")
def get_txn_submissions(assignment_id: int, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """Returns all submissions for the transaction demo panel."""
    require_assignment_access(db, current_user, assignment_id)
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            """SELECT s.submission_id, s.score, s.is_late,
                      st.name AS student_name, st.roll_number,
                      s.assignment_id
               FROM submission s
               JOIN student st ON s.student_id = st.student_id
               WHERE s.assignment_id = %s
               ORDER BY s.submission_id""",
            (assignment_id,)
        )
        rows = cursor.fetchall()
        locked_ids = [item[0] for item in _held.all()]
        for r in rows:
            r['is_locked'] = r['submission_id'] in locked_ids
        return {"submissions": rows, "total": len(rows)}
    except Error as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()


@router.post("/txn/acquire-lock/{submission_id}")
def acquire_lock(submission_id: int, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """
    Session A: Opens a transaction and acquires FOR UPDATE NOWAIT.
    Holds the connection open in a background thread until commit/rollback.
    """
    require_submission_access(db, current_user, submission_id)
    from api.database import get_db_connection

    # Release any stale lock first
    old = _held.pop(submission_id)
    if old:
        try:
            old['conn'].rollback()
            old['cursor'].close()
            old['conn'].close()
        except Exception:
            pass

    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="DB connection failed")

    cursor = conn.cursor(dictionary=True)
    try:
        conn.start_transaction()
        cursor.execute(
            "SELECT submission_id, score FROM submission WHERE submission_id = %s FOR UPDATE NOWAIT",
            (submission_id,)
        )
        row = cursor.fetchone()
        if not row:
            conn.rollback(); cursor.close(); conn.close()
            raise HTTPException(status_code=404, detail=f"Submission #{submission_id} not found.")

        # Also fetch max_score for this assignment
        cursor.execute(
            """SELECT a.max_score FROM assignment a
               JOIN submission s ON a.assignment_id = s.assignment_id
               WHERE s.submission_id = %s""",
            (submission_id,)
        )
        ms_row = cursor.fetchone()
        max_score = ms_row['max_score'] if ms_row and ms_row.get('max_score') is not None else None

        _held.set(submission_id, {
            "conn": conn,
            "cursor": cursor,
            "locked_at": _dt.datetime.now().strftime("%H:%M:%S"),
        })

        return {
            "status": "locked",
            "message": f"🔒 FOR UPDATE NOWAIT acquired on submission #{submission_id}. Transaction is OPEN — other sessions will get HTTP 409 until COMMIT or ROLLBACK.",
            "submission_id": submission_id,
            "current_score": row.get("score"),
            "max_score": max_score,
        }
    except HTTPException:
        raise
    except Error as e:
        try: conn.rollback(); cursor.close(); conn.close()
        except Exception: pass
        if e.errno in (1205, 1213, 3572):
            raise HTTPException(status_code=409, detail=f"⚠ Submission #{submission_id} is already locked by another session.")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/txn/commit/{submission_id}")
def commit_transaction(submission_id: int, score: float, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """
    Session A: Validates score against assignment max_score, then COMMIT.
    If score is negative or exceeds max_score → auto ROLLBACK (demonstrates constraint-triggered rollback).
    """
    require_submission_access(db, current_user, submission_id)
    held = _held.pop(submission_id)
    if not held:
        raise HTTPException(status_code=400, detail=f"No open transaction for submission #{submission_id}. Acquire a lock first.")

    conn   = held["conn"]
    cursor = held["cursor"]
    try:
        # Fetch max_score for this submission's assignment
        cursor.execute(
            """SELECT a.max_score FROM assignment a
               JOIN submission s ON a.assignment_id = s.assignment_id
               WHERE s.submission_id = %s""",
            (submission_id,)
        )
        row = cursor.fetchone()
        max_score = row['max_score'] if row and row.get('max_score') is not None else None

        # Validate score — auto-rollback if invalid
        if score < 0:
            conn.rollback()
            return {
                "status": "rolled_back",
                "message": f"↩ AUTO ROLLBACK — Score {score} is negative. Scores must be ≥ 0. Transaction aborted, lock released.",
                "reason": "negative_score",
                "submission_id": submission_id,
            }

        if max_score is not None and score > max_score:
            conn.rollback()
            return {
                "status": "rolled_back",
                "message": f"↩ AUTO ROLLBACK — Score {score} exceeds max score of {max_score} for this assignment. Transaction aborted, lock released.",
                "reason": "exceeds_max",
                "max_score": max_score,
                "submission_id": submission_id,
            }

        # Valid — commit
        cursor.execute(
            "UPDATE submission SET score = %s WHERE submission_id = %s",
            (score, submission_id)
        )
        conn.commit()
        return {
            "status": "committed",
            "message": f"✅ COMMIT — submission #{submission_id} graded {score}/{max_score if max_score else '?'}. Lock released.",
            "submission_id": submission_id,
            "score": score,
            "max_score": max_score,
        }
    except Error as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        try: cursor.close(); conn.close()
        except Exception: pass


@router.post("/txn/rollback/{submission_id}")
def rollback_transaction(submission_id: int, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """Session A: ROLLBACK — releases lock, no changes saved."""
    require_submission_access(db, current_user, submission_id)
    held = _held.pop(submission_id)
    if not held:
        raise HTTPException(status_code=400, detail=f"No open transaction for submission #{submission_id}.")
    try:
        held["conn"].rollback()
    except Exception:
        pass
    finally:
        try: held["cursor"].close(); held["conn"].close()
        except Exception: pass

    return {
        "status": "rolled_back",
        "message": f"↩ ROLLBACK — submission #{submission_id} lock released. No changes saved.",
        "submission_id": submission_id,
    }


@router.post("/txn/conflict/{submission_id}")
def conflict_test(submission_id: int, score: float = 50, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """
    Session B: Attempts FOR UPDATE NOWAIT on the same row.
    If Session A holds the lock → immediate HTTP 409 (conflict demonstrated).
    If no lock → grades successfully.
    """
    require_submission_access(db, current_user, submission_id)
    from api.database import get_db_connection
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="DB connection failed")

    cursor = conn.cursor(dictionary=True)
    try:
        conn.start_transaction()
        try:
            cursor.execute(
                "SELECT submission_id FROM submission WHERE submission_id = %s FOR UPDATE NOWAIT",
                (submission_id,)
            )
            cursor.fetchone()
        except Error as lock_err:
            conn.rollback()
            if lock_err.errno in (1205, 1213, 3572):
                raise HTTPException(
                    status_code=409,
                    detail=f"🚫 CONFLICT — Submission #{submission_id} is locked by Session A. Session B aborted (NOWAIT). This is a conflicting transaction."
                )
            raise HTTPException(status_code=500, detail=str(lock_err))

        # No conflict — grade it
        cursor.execute(
            "UPDATE submission SET score = %s WHERE submission_id = %s",
            (score, submission_id)
        )
        conn.commit()
        return {
            "status": "committed",
            "message": f"✅ Session B graded submission #{submission_id} with score {score} (no conflict — Session A had no lock).",
            "submission_id": submission_id,
            "score": score,
        }
    except HTTPException:
        raise
    except Error as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        try: cursor.close(); conn.close()
        except Exception: pass


@router.get("/txn/active-locks")
def get_active_locks():
    """Returns currently held locks."""
    return {
        "active_locks": [
            {"submission_id": sid, "locked_at": data["locked_at"]}
            for sid, data in _held.all()
        ]
    }
