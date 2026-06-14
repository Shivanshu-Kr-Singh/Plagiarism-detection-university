from fastapi import APIRouter, Depends, HTTPException, status
from mysql.connector import MySQLConnection, Error
from .database import get_db
from .schemas import (
    CreateUserRequest, CreateCourseRequest, CreateCourseOfferingRequest,
    AdminAssignSectionRequest, AdminAssignTASectionRequest, AdminChangePasswordRequest
)

router = APIRouter()

@router.post("/create-user")
def create_user(req: CreateUserRequest, db: MySQLConnection = Depends(get_db)):
    """
    Creates a user dynamically and cascades the insertion to the specific role table.
    Wraps the tandem inserts in a strict ACID transaction to prevent orphans.
    """
    cursor = db.cursor()
    try:
        db.start_transaction()
        
        cursor.execute("INSERT INTO useraccount (username, password_hash, role) VALUES (%s, %s, %s)", 
                       (req.username, req.password, req.role))
        user_id = cursor.lastrowid
        
        if req.role == 'Instructor':
            cursor.execute("INSERT INTO instructor (name, email, department, user_id) VALUES (%s, %s, %s, %s)", 
                           (req.name, req.email, req.department, user_id))
        elif req.role == 'TA':
            cursor.execute("INSERT INTO teachingassistant (name, email, branch, program, user_id) VALUES (%s, %s, %s, %s, %s)", 
                           (req.name, req.email, req.branch, req.program, user_id))
        elif req.role == 'Student':
            cursor.execute("INSERT INTO student (name, email, branch, batch, current_year, roll_number, user_id) VALUES (%s, %s, %s, %s, %s, %s, %s)", 
                           (req.name, req.email, req.branch, req.batch, req.current_year, req.roll_number, user_id))
        elif req.role == 'Admin':
            pass
        else:
            raise ValueError("Invalid Role Specified")
            
        db.commit()
        return {"message": "User created successfully", "user_id": user_id, "role": req.role}
        
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Error as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database cascade failed: {str(e)}")
    finally:
        cursor.close()

@router.post("/create-course")
def create_course(req: CreateCourseRequest, db: MySQLConnection = Depends(get_db)):
    cursor = db.cursor()
    try:
        db.start_transaction()
        cursor.execute(
            "INSERT INTO course (course_code, course_name, department) VALUES (%s, %s, %s)",
            (req.course_code, req.course_name, req.department)
        )
        course_id = cursor.lastrowid
        db.commit()
        return {"message": "Course created successfully", "course_id": course_id}
    except Error as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()

@router.post("/create-offering")
def create_offering(req: CreateCourseOfferingRequest, db: MySQLConnection = Depends(get_db)):
    """
    Binds an existing generic Course to a specific execution Offering structure (Section + Instructor).
    """
    cursor = db.cursor()
    try:
        db.start_transaction()
        cursor.execute(
            "INSERT INTO courseoffering (academic_year, semester, course_id, section_id, instructor_id) VALUES (%s, %s, %s, %s, %s)", 
            (req.academic_year, req.semester, req.course_id, req.section_id, req.instructor_id)
        )
        offering_id = cursor.lastrowid
        db.commit()
        return {"message": "Course Offering successfully dispatched", "offering_id": offering_id}
    except Error as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()

# ─────────────────────────────────────────────────────────────
# DATA FETCH ENDPOINTS (for dropdowns / admin views)
# ─────────────────────────────────────────────────────────────

@router.get("/students")
def get_all_students(db: MySQLConnection = Depends(get_db)):
    """Returns all students for Admin dropdowns."""
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT student_id, name, email, roll_number FROM student")
        return {"students": cursor.fetchall()}
    except Error as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()

@router.get("/courses")
def get_all_courses(db: MySQLConnection = Depends(get_db)):
    """Returns all generic courses."""
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT course_id, course_code, course_name FROM course")
        return {"courses": cursor.fetchall()}
    except Error as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()

@router.get("/offerings")
def get_all_offerings(db: MySQLConnection = Depends(get_db)):
    """Returns all course offerings with course name and section details."""
    cursor = db.cursor(dictionary=True)
    try:
        query = """
            SELECT o.offering_id, c.course_code, c.course_name, o.section_id, i.name as instructor_name
            FROM courseoffering o
            JOIN course c ON o.course_id = c.course_id
            JOIN instructor i ON o.instructor_id = i.instructor_id
        """
        cursor.execute(query)
        return {"offerings": cursor.fetchall()}
    except Error as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()

@router.get("/tas")
def get_all_tas(db: MySQLConnection = Depends(get_db)):
    """Returns all TAs for Admin dropdowns."""
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT ta_id, name, email FROM teachingassistant")
        return {"tas": cursor.fetchall()}
    except Error as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()

# ─────────────────────────────────────────────────────────────
# ENROLLMENT MANAGEMENT (Admin assigns sections)
# ─────────────────────────────────────────────────────────────

@router.get("/pending-enrollments")
def get_pending_enrollments(db: MySQLConnection = Depends(get_db)):
    """
    Returns all student enrollments that are still 'Pending' section assignment.
    Admin reviews this list and assigns sections.
    """
    cursor = db.cursor(dictionary=True)
    try:
        query = """
            SELECT 
                e.enrollment_id,
                st.name as student_name,
                st.roll_number,
                c.course_code,
                c.course_name,
                e.status,
                e.offering_id
            FROM enrollment e
            JOIN student st ON e.student_id = st.student_id
            JOIN courseoffering co ON e.offering_id = co.offering_id
            JOIN course c ON co.course_id = c.course_id
            WHERE e.status = 'Pending'
            ORDER BY e.enrollment_id
        """
        cursor.execute(query)
        return {"enrollments": cursor.fetchall()}
    except Error as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()

@router.put("/assign-student-section")
def assign_student_section(req: AdminAssignSectionRequest, db: MySQLConnection = Depends(get_db)):
    """
    Admin assigns a student to a specific course offering (section).
    Updates enrollment record from 'Pending' → 'Registered' and sets the offering_id.
    """
    cursor = db.cursor()
    try:
        db.start_transaction()
        
        cursor.execute("SELECT enrollment_id FROM enrollment WHERE enrollment_id = %s FOR UPDATE NOWAIT", (req.enrollment_id,))
        if not cursor.fetchone():
            db.rollback()
            raise HTTPException(status_code=404, detail="Enrollment not found")
        
        cursor.execute(
            "UPDATE enrollment SET offering_id = %s, status = 'Registered' WHERE enrollment_id = %s",
            (req.offering_id, req.enrollment_id)
        )
        db.commit()
        return {"message": "Student assigned to section successfully"}
    except Error as e:
        db.rollback()
        if e.errno in (1205, 1213, 3572):
            raise HTTPException(status_code=409, detail="Enrollment record is locked. Try again.")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()

@router.post("/assign-ta-section")
def assign_ta_section(req: AdminAssignTASectionRequest, db: MySQLConnection = Depends(get_db)):
    """
    Admin assigns a TA to a course offering (section).
    Wrapped in a transaction so the duplicate check and insert are atomic.
    """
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
            raise HTTPException(status_code=400, detail="TA is already assigned to this section.")

        cursor.execute(
            "INSERT INTO ta_assignment (ta_id, offering_id, group_no) VALUES (%s, %s, 0)",
            (req.ta_id, req.offering_id)
        )
        db.commit()
        return {"message": "TA assigned to section. Instructor will assign the group number."}
    except HTTPException:
        raise
    except Error as e:
        db.rollback()
        if e.errno in (1205, 1213, 3572):
            raise HTTPException(status_code=409, detail="Offering is currently locked. Try again.")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()


@router.put("/change-user-password")
def admin_change_user_password(req: AdminChangePasswordRequest, db: MySQLConnection = Depends(get_db)):
    """
    Admin override: change any user's password without knowing the old one.
    Wrapped in a transaction with a row lock to prevent concurrent password changes.
    """
    cursor = db.cursor(dictionary=True)
    try:
        db.start_transaction()

        # Lock the user row before updating
        cursor.execute(
            "SELECT user_id FROM useraccount WHERE username = %s FOR UPDATE NOWAIT",
            (req.target_username,)
        )
        user = cursor.fetchone()
        if not user:
            db.rollback()
            raise HTTPException(status_code=404, detail=f"User '{req.target_username}' not found.")

        cursor.execute(
            "UPDATE useraccount SET password_hash = %s WHERE username = %s",
            (req.new_password, req.target_username)
        )
        db.commit()
        return {"message": f"Password for '{req.target_username}' updated successfully."}
    except HTTPException:
        raise
    except Error as e:
        db.rollback()
        if e.errno in (1205, 1213, 3572):
            raise HTTPException(status_code=409, detail="User account is currently locked. Try again.")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()


# ── SQL Query Runner ──────────────────────────────────────────────────────────

from pydantic import BaseModel as RunQueryBase

class RunQueryRequest(RunQueryBase):
    sql: str

@router.post("/run-query")
def run_query(req: RunQueryRequest, db: MySQLConnection = Depends(get_db)):
    """
    Executes a SQL query and returns results.
    SELECT queries return rows. Non-SELECT queries return affected row count.
    Dangerous operations (DROP, TRUNCATE, ALTER) are blocked.
    """
    sql = req.sql.strip()
    if not sql:
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    # Safety: block destructive DDL
    upper = sql.upper()
    blocked = ['DROP ', 'TRUNCATE ', 'ALTER ', 'CREATE TABLE', 'CREATE DATABASE', 'GRANT ', 'REVOKE ']
    for b in blocked:
        if b in upper:
            raise HTTPException(status_code=403, detail=f"Operation '{b.strip()}' is not allowed through the query runner.")

    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(sql)

        if upper.startswith('SELECT') or upper.startswith('SHOW') or upper.startswith('DESCRIBE') or upper.startswith('EXPLAIN'):
            rows = cursor.fetchall()
            # Convert non-serializable types (datetime, Decimal) to strings
            import decimal, datetime
            def serialize(v):
                if isinstance(v, (datetime.datetime, datetime.date)):
                    return str(v)
                if isinstance(v, decimal.Decimal):
                    return float(v)
                return v
            clean = [{k: serialize(v) for k, v in row.items()} for row in rows]
            return {
                "type": "select",
                "columns": list(clean[0].keys()) if clean else (list(rows[0].keys()) if rows else []),
                "rows": clean,
                "row_count": len(clean),
            }
        else:
            db.commit()
            return {
                "type": "write",
                "affected_rows": cursor.rowcount,
                "message": f"Query executed successfully. {cursor.rowcount} row(s) affected."
            }
    except Error as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"SQL Error: {str(e)}")
    finally:
        cursor.close()
