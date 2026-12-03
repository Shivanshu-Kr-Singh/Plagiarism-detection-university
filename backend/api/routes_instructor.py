import os

from fastapi import APIRouter, Depends, HTTPException, status
from mysql.connector import Error, MySQLConnection

from .access import (
    acting_user_id,
    require_assignment_access,
    require_enrollment_access,
    require_offering_access,
    require_submission_access,
    require_ta_assignment_access,
)
from .database import get_db
from .schemas import (
    AssignTARequest,
    CreateAssignmentRequest,
    InstructorAssignGroupRequest,
    InstructorAssignTAGroupRequest,
    ModifyAssignmentRequest,
)
from .security import get_current_user

router = APIRouter()

@router.get("/courses")
def get_instructor_courses(user_id: int | None = None, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """Fetches course offerings for the instructor by resolving user_id."""
    user_id = acting_user_id(current_user, user_id)
    cursor = db.cursor(dictionary=True)
    try:
        # Resolve instructor_id from user_id
        cursor.execute("SELECT instructor_id FROM instructor WHERE user_id = %s", (user_id,))
        instructor = cursor.fetchone()
        if not instructor:
            return {"courses": []}
        
        instructor_id = instructor['instructor_id']
        
        query = """
            SELECT o.offering_id as id, c.course_code, c.course_name as name, o.section_id
            FROM courseoffering o
            JOIN course c ON o.course_id = c.course_id
            WHERE o.instructor_id = %s
        """
        cursor.execute(query, (instructor_id,))
        return {"courses": cursor.fetchall()}
    except Error as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))
    finally:
        cursor.close()

@router.post("/create-assignment")
def create_assignment(req: CreateAssignmentRequest, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """
    Creates a new assignment linked to a specific course offering.
    """
    require_offering_access(db, current_user, req.offering_id)
    cursor = db.cursor()
    try:
        db.start_transaction()

        cursor.execute("SELECT offering_id FROM courseoffering WHERE offering_id = %s FOR UPDATE NOWAIT", (req.offering_id,))
        if not cursor.fetchone():
            db.rollback()
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course offering not found.")

        query = """
            INSERT INTO assignment (offering_id, title, due_date, max_score)
            VALUES (%s, %s, %s, %s)
        """
        cursor.execute(query, (req.offering_id, req.title, req.deadline, req.max_score))
        assignment_id = cursor.lastrowid

        db.commit()
        return {"message": "Assignment created successfully", "assignment_id": assignment_id}

    except Error as e:
        db.rollback()
        if e.errno in (1205, 1213, 3572):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Course offering is currently locked.")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Database error: {str(e)}")
    finally:
        cursor.close()


@router.get("/assignments/{offering_id}")
def get_instructor_assignments(offering_id: int, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """
    Returns all assignments for a given course offering.
    """
    require_offering_access(db, current_user, offering_id)
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            """SELECT assignment_id as id, title, description,
                      due_date, created_date, max_score
               FROM assignment WHERE offering_id = %s ORDER BY due_date ASC""",
            (offering_id,)
        )
        rows = cursor.fetchall()
        for r in rows:
            r.setdefault('plagiarism_threshold', 30)
        return {"assignments": rows}
    except Error as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()


@router.get("/submissions/{assignment_id}")
def get_instructor_submissions(assignment_id: int, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """Returns all submissions for this assignment."""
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
                st.name        AS student_name,
                st.roll_number,
                ua.username    AS graded_by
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
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()

@router.put("/modify-assignment/{assignment_id}")
def modify_assignment(assignment_id: int, req: ModifyAssignmentRequest, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """
    Modifies assignment properties. 
    I implement a strict lock to prevent race conditions with active submissions.
    """
    require_assignment_access(db, current_user, assignment_id)
    cursor = db.cursor()
    try:
        db.start_transaction()
        
        # Strict locking: Don't allow modification if students are currently submitting "FOR UPDATE NOWAIT"
        cursor.execute("SELECT assignment_id FROM assignment WHERE assignment_id = %s FOR UPDATE NOWAIT", (assignment_id,))
        if not cursor.fetchone():
            db.rollback()
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found")
            
        changes = []
        params = []
        if req.title is not None:
             changes.append("title = %s")
             params.append(req.title)
        if req.plagiarism_threshold is not None:
             changes.append("plagiarism_threshold = %s")
             params.append(req.plagiarism_threshold)
        if req.deadline is not None:
             changes.append("due_date = %s")
             params.append(req.deadline)
             
        if not changes:
            db.rollback()
            return {"message": "No fields provided to update."}
             
        params.append(assignment_id)
        query = f"UPDATE assignment SET {', '.join(changes)} WHERE assignment_id = %s"
        cursor.execute(query, params)
             
        db.commit()
        return {"message": "Assignment modified successfully"}
        
    except Error as e:
        db.rollback()
        if e.errno in (1205, 1213, 3572):
             raise HTTPException(
                 status_code=status.HTTP_409_CONFLICT, 
                 detail="Assignment is actively locked, possibly by active student submissions or TA grading. Try again shortly."
             )
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))
    finally:
        cursor.close()

@router.post("/assign-ta")
def assign_ta(req: AssignTARequest, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """Assigns a TA to a course offering atomically."""
    require_offering_access(db, current_user, req.offering_id)
    cursor = db.cursor()
    try:
        db.start_transaction()

        # Lock the offering row to prevent concurrent duplicate assignments
        cursor.execute(
            "SELECT offering_id FROM courseoffering WHERE offering_id = %s FOR UPDATE NOWAIT",
            (req.offering_id,)
        )
        if not cursor.fetchone():
            db.rollback()
            raise HTTPException(status_code=404, detail="Course offering not found.")

        # Atomic duplicate check
        cursor.execute(
            "SELECT ta_assignment_id FROM ta_assignment WHERE ta_id = %s AND offering_id = %s",
            (req.ta_id, req.offering_id)
        )
        if cursor.fetchone():
            db.rollback()
            raise HTTPException(status_code=400, detail="TA is already assigned to this offering.")

        cursor.execute(
            "INSERT INTO ta_assignment (ta_id, offering_id, group_no) VALUES (%s, %s, %s)",
            (req.ta_id, req.offering_id, req.group_no)
        )
        db.commit()
        return {"message": "TA assigned successfully"}
    except HTTPException:
        raise
    except Error as e:
        db.rollback()
        if e.errno in (1205, 1213, 3572):
            raise HTTPException(status_code=409, detail="Offering is currently locked. Try again.")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))
    finally:
        cursor.close()

@router.get("/tas")
def get_tas(db: MySQLConnection = Depends(get_db)):
    """
    Fetches all TAs for selection.
    """
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT ta_id, name, email FROM teachingassistant")
        return {"tas": cursor.fetchall()}
    except Error as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()

@router.get("/enrolled-students")
def get_enrolled_students(user_id: int | None = None, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """
    Returns all students enrolled in the instructor's course offerings.
    Includes enrollment_id, student info, section, and current group_no (or NULL).
    """
    user_id = acting_user_id(current_user, user_id)
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT instructor_id FROM instructor WHERE user_id = %s", (user_id,))
        instructor = cursor.fetchone()
        if not instructor:
            return {"students": []}
        instructor_id = instructor['instructor_id']

        query = """
            SELECT 
                e.enrollment_id,
                st.name as student_name,
                st.roll_number,
                c.course_code,
                c.course_name,
                o.section_id,
                e.group_no,
                e.status
            FROM courseoffering o
            JOIN enrollment e ON o.offering_id = e.offering_id
            JOIN student st ON e.student_id = st.student_id
            JOIN course c ON o.course_id = c.course_id
            WHERE o.instructor_id = %s
            ORDER BY c.course_code, o.section_id, st.name
        """
        cursor.execute(query, (instructor_id,))
        return {"students": cursor.fetchall()}
    except Error as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()

@router.put("/assign-student-group")
def assign_student_group(req: InstructorAssignGroupRequest, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """
    Instructor assigns a group number to a student in their course.
    """
    require_enrollment_access(db, current_user, req.enrollment_id)
    cursor = db.cursor()
    try:
        db.start_transaction()
        cursor.execute(
            "UPDATE enrollment SET group_no = %s WHERE enrollment_id = %s",
            (req.group_no, req.enrollment_id)
        )
        if cursor.rowcount == 0:
            db.rollback()
            raise HTTPException(status_code=404, detail="Enrollment not found")
        db.commit()
        return {"message": f"Group {req.group_no} assigned successfully"}
    except Error as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()

@router.put("/assign-ta-group")
def assign_ta_group(req: InstructorAssignTAGroupRequest, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """
    Instructor assigns a group number to a TA assignment.
    """
    require_ta_assignment_access(db, current_user, req.ta_assignment_id)
    cursor = db.cursor()
    try:
        db.start_transaction()
        cursor.execute(
            "UPDATE ta_assignment SET group_no = %s WHERE ta_assignment_id = %s",
            (req.group_no, req.ta_assignment_id)
        )
        if cursor.rowcount == 0:
            db.rollback()
            raise HTTPException(status_code=404, detail="TA Assignment not found")
        db.commit()
        return {"message": f"Group {req.group_no} assigned to TA successfully"}
    except Error as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()

@router.get("/ta-assignments")
def get_ta_assignments_for_instructor(user_id: int | None = None, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """
    Returns all TA assignments for the instructor's course offerings.
    Shows group_no (may be NULL if not yet assigned).
    """
    user_id = acting_user_id(current_user, user_id)
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT instructor_id FROM instructor WHERE user_id = %s", (user_id,))
        instructor = cursor.fetchone()
        if not instructor:
            return {"tas": []}
        instructor_id = instructor['instructor_id']

        query = """
            SELECT 
                ta_a.ta_assignment_id,
                ta.name as ta_name,
                ta.email,
                c.course_code,
                o.section_id,
                ta_a.group_no
            FROM ta_assignment ta_a
            JOIN teachingassistant ta ON ta_a.ta_id = ta.ta_id
            JOIN courseoffering o ON ta_a.offering_id = o.offering_id
            JOIN course c ON o.course_id = c.course_id
            WHERE o.instructor_id = %s
            ORDER BY c.course_code, o.section_id
        """
        cursor.execute(query, (instructor_id,))
        return {"tas": cursor.fetchall()}
    except Error as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()


@router.get("/report/{new_submission_id}/{old_submission_id}")
def get_plagiarism_report(new_submission_id: int, old_submission_id: int, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """
    On-demand report for instructors: same as TA report endpoint.
    """
    require_submission_access(db, current_user, new_submission_id)
    require_submission_access(db, current_user, old_submission_id)
    cursor = db.cursor(dictionary=True)
    try:
        least = min(new_submission_id, old_submission_id)
        greatest = max(new_submission_id, old_submission_id)
        cursor.execute(
            """SELECT similarity_percentage, threshold_used, is_flagged, compared_at
               FROM similarityreport
               WHERE least_id = %s AND greatest_id = %s
               ORDER BY similarity_percentage DESC LIMIT 1""",
            (least, greatest)
        )
        report_row = cursor.fetchone()

        cursor.execute("SELECT file_path FROM submission WHERE submission_id = %s", (new_submission_id,))
        new_sub = cursor.fetchone()
        cursor.execute("SELECT file_path FROM submission WHERE submission_id = %s", (old_submission_id,))
        old_sub = cursor.fetchone()

        if not new_sub or not old_sub:
            raise HTTPException(status_code=404, detail="One or both submissions not found.")

        def read_file_safe(path):
            if not path or not os.path.exists(path):
                return f"[File not found on server: {path}]"
            try:
                with open(path, encoding='utf-8', errors='replace') as f:
                    return f.read()
            except Exception as e:
                return f"[Error reading file: {str(e)}]"

        return {
            "new_submission": {
                "id": new_submission_id,
                "path": new_sub['file_path'],
                "content": read_file_safe(new_sub['file_path']),
            },
            "old_submission": {
                "id": old_submission_id,
                "path": old_sub['file_path'],
                "content": read_file_safe(old_sub['file_path']),
            },
            "similarity": report_row['similarity_percentage'] if report_row else None,
            "threshold": report_row['threshold_used'] if report_row else None,
            "is_flagged": bool(report_row['is_flagged']) if report_row else False,
            "compared_at": str(report_row['compared_at']) if report_row else None,
        }
    except HTTPException:
        raise
    except Error as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()


@router.get("/similarity-reports/{assignment_id}")
def get_instructor_similarity_reports(assignment_id: int, threshold: float = None, db: MySQLConnection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """
    Returns all similarity report pairs for a given assignment.
    Finds reports where EITHER submission belongs to this assignment.
    """
    require_assignment_access(db, current_user, assignment_id)
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT submission_id FROM submission WHERE assignment_id = %s",
            (assignment_id,)
        )
        sub_ids = [r['submission_id'] for r in cursor.fetchall()]

        if not sub_ids:
            return {"reports": []}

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
