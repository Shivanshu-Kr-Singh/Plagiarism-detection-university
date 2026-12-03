import os

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from mysql.connector import Error, MySQLConnection

from core.config import CODE_EXTENSIONS, TEXT_EXTENSIONS

from .access import acting_user_id, require_assignment_access, require_offering_access
from .database import get_db
from .schemas import EnrollCourseRequest
from .security import get_current_user, require_roles
from .services import process_student_upload, run_batch_plagiarism_check

router = APIRouter()

@router.get("/courses/available")
def get_available_courses(student_id: int | None = None, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    student_id = acting_user_id(current_user, student_id)
    cursor = db.cursor(dictionary=True)
    try:
        query = """
            SELECT DISTINCT c.course_id as id, c.course_code, c.course_name as name
            FROM course c
            WHERE c.course_id NOT IN (
                SELECT co.course_id FROM courseoffering co
                JOIN enrollment e ON co.offering_id = e.offering_id
                JOIN student s ON e.student_id = s.student_id
                WHERE s.user_id = %s
            )
            AND c.course_id NOT IN (
                SELECT co2.course_id FROM courseoffering co2
                JOIN enrollment e2 ON co2.offering_id = e2.offering_id
                JOIN student s2 ON e2.student_id = s2.student_id
                WHERE s2.user_id = %s AND e2.status = 'Pending'
            )
        """
        cursor.execute(query, (student_id, student_id))
        return {"courses": cursor.fetchall()}
    except Error as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()


@router.get("/courses/registered")
def get_registered_courses(student_id: int | None = None, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    student_id = acting_user_id(current_user, student_id)
    cursor = db.cursor(dictionary=True)
    try:
        query = """
            SELECT
                e.enrollment_id, c.course_code, c.course_name as name,
                e.status, e.group_no, o.offering_id, o.section_id, i.name as instructor
            FROM enrollment e
            JOIN student s ON e.student_id = s.student_id
            LEFT JOIN courseoffering o ON e.offering_id = o.offering_id
            LEFT JOIN course c ON o.course_id = c.course_id
            LEFT JOIN instructor i ON o.instructor_id = i.instructor_id
            WHERE s.user_id = %s
        """
        cursor.execute(query, (student_id,))
        return {"courses": cursor.fetchall()}
    except Error as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()


@router.post("/enroll")
def enroll_course(req: EnrollCourseRequest, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    req.user_id = acting_user_id(current_user, req.user_id)
    cursor = db.cursor()
    try:
        db.start_transaction()

        cursor.execute("SELECT student_id FROM student WHERE user_id = %s", (req.user_id,))
        student_val = cursor.fetchone()
        if not student_val:
            db.rollback()
            raise HTTPException(status_code=404, detail="Student identity not found")
        native_student_id = student_val[0]

        cursor.execute("SELECT offering_id FROM courseoffering WHERE course_id = %s LIMIT 1", (req.course_id,))
        offering = cursor.fetchone()
        if not offering:
            db.rollback()
            raise HTTPException(status_code=404, detail="No section available for this course yet")
        offering_id = offering[0]

        cursor.execute(
            """SELECT e.enrollment_id FROM enrollment e
               JOIN courseoffering co ON e.offering_id = co.offering_id
               WHERE e.student_id = %s AND co.course_id = %s""",
            (native_student_id, req.course_id)
        )
        if cursor.fetchall():
            db.rollback()
            raise HTTPException(status_code=400, detail="Already registered for this course.")

        cursor.execute("SELECT offering_id FROM courseoffering WHERE offering_id = %s FOR UPDATE NOWAIT", (offering_id,))
        if not cursor.fetchone():
            db.rollback()
            raise HTTPException(status_code=404, detail="Offering not found during lock.")

        cursor.execute(
            "INSERT INTO enrollment (student_id, offering_id, status) VALUES (%s, %s, 'Pending')",
            (native_student_id, offering_id)
        )
        db.commit()
        return {"message": "Registration submitted. Admin will assign you to a section shortly."}

    except HTTPException:
        raise
    except Error as e:
        db.rollback()
        if e.errno == 1062:
            raise HTTPException(status_code=400, detail="Already registered for this course.")
        if e.errno in (1205, 1213, 3572):
            raise HTTPException(status_code=409, detail="Course is currently locked. Please try again.")
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    finally:
        cursor.close()


@router.get("/assignments/{offering_id}")
def get_student_assignments(offering_id: int, student_id: int | None = None, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    student_id = acting_user_id(current_user, student_id)
    require_offering_access(db, current_user, offering_id)
    cursor = db.cursor(dictionary=True)
    try:
        # student_id here is user_id from localStorage — resolve to internal student_id
        cursor.execute("SELECT student_id FROM student WHERE user_id = %s", (student_id,))
        student = cursor.fetchone()
        if not student:
            raise HTTPException(status_code=404, detail="Student not found")
        native_student_id = student['student_id']

        query = """
            SELECT
                a.assignment_id as id,
                a.title,
                a.due_date as deadline,
                a.max_score,
                sub.submission_id,
                sub.score as grade,
                CASE WHEN sub.submission_id IS NOT NULL THEN 'Submitted' ELSE 'Pending' END as status
            FROM assignment a
            LEFT JOIN submission sub
                ON a.assignment_id = sub.assignment_id AND sub.student_id = %s
            WHERE a.offering_id = %s
            ORDER BY a.due_date ASC
        """
        cursor.execute(query, (native_student_id, offering_id))
        return {"assignments": cursor.fetchall()}
    except Error as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()


@router.post("/submit")
async def submit_assignment(
    background_tasks: BackgroundTasks,
    assignment_id: int = Form(...),
    student_id: int = Form(...),   # user_id from localStorage — resolved below
    file: UploadFile = File(...),
    db: MySQLConnection = Depends(get_db),
    current_user: dict = Depends(require_roles("Student")),
):
    """
    Handles student file uploads.
    I resolve the global user_id to the internal student_id before inserting.
    """
    if student_id != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="You can only submit as yourself.")
    require_assignment_access(db, current_user, assignment_id)  # must be enrolled in the course
    ext = os.path.splitext(file.filename or "")[1].lower()
    allowed = TEXT_EXTENSIONS | CODE_EXTENSIONS
    if ext not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(allowed))}",
        )
    cursor = db.cursor(dictionary=True)
    try:
        db.start_transaction()

        # Resolve user_id to internal student_id
        cursor.execute("SELECT student_id FROM student WHERE user_id = %s", (student_id,))
        student_row = cursor.fetchone()
        if not student_row:
            db.rollback()
            raise HTTPException(
                status_code=404,
                detail=f"No student record found for user_id={student_id}."
            )
        native_student_id = student_row['student_id']

        # Lock assignment row
        cursor.execute(
            "SELECT due_date FROM assignment WHERE assignment_id = %s FOR UPDATE NOWAIT",
            (assignment_id,)
        )
        if not cursor.fetchone():
            db.rollback()
            raise HTTPException(status_code=404, detail=f"Assignment {assignment_id} not found.")

        # Prevent duplicate submission
        cursor.execute(
            "SELECT submission_id FROM submission WHERE assignment_id = %s AND student_id = %s",
            (assignment_id, native_student_id)
        )
        if cursor.fetchone():
            db.rollback()
            raise HTTPException(status_code=400, detail="You have already submitted this assignment.")

        # Save file to disk
        file_path = await process_student_upload(file, assignment_id, native_student_id)

        # Insert submission record
        cursor.execute(
            "INSERT INTO submission (assignment_id, student_id, file_path) VALUES (%s, %s, %s)",
            (assignment_id, native_student_id, file_path)
        )
        submission_id = cursor.lastrowid
        db.commit()

        # Trigger ML check in background
        background_tasks.add_task(run_batch_plagiarism_check, submission_id)

        return {
            "message": "Submission uploaded successfully and dispatched for Similarity Check.",
            "submission_id": submission_id,
            "file": file.filename
        }

    except HTTPException:
        raise
    except Error as e:
        db.rollback()
        if e.errno in (1205, 1213, 3572):
            raise HTTPException(status_code=409, detail="Assignment is currently locked. Try again shortly.")
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Unexpected error during submission: {str(e)}")
    finally:
        cursor.close()
