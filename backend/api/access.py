"""Authorisation beyond the role: who is acting, and may they touch this object?

Router-level RBAC (``require_roles``) answers "is this a TA?". It cannot answer
"is this TA assigned to *this* course?", or "is this ``user_id`` really the
caller?". Two helpers cover that:

* :func:`acting_user_id` takes the caller's identity from the JWT. A client may
  still send ``user_id`` (older frontends do) but it must match; only an
  administrator may act for someone else.
* ``require_*_access`` check that the caller owns, teaches, assists or is
  enrolled in the course an object belongs to. Administrators pass.

The lookups end with a commit, so call them *before* ``db.start_transaction()``.
"""

import logging
from typing import Any

from fastapi import HTTPException
from mysql.connector import Error, MySQLConnection

logger = logging.getLogger(__name__)

User = dict[str, Any]


def _is_admin(user: User) -> bool:
    return user["role"].lower() == "admin"


def acting_user_id(user: User, requested: int | None = None) -> int:
    """Return the user ID an endpoint should act for.

    Args:
        user: The authenticated user's token claims.
        requested: A ``user_id`` supplied by the client, if any.

    Returns:
        The caller's own ID. For administrators, the requested ID.

    Raises:
        HTTPException: 403 if a non-admin names someone else; 400 if an admin
            names nobody.
    """
    if _is_admin(user):
        if requested is None:
            raise HTTPException(status_code=400, detail="Administrators must say which user to act for (user_id).")
        return requested
    if requested is not None and requested != user["user_id"]:
        raise HTTPException(status_code=403, detail="You can only act on your own account.")
    return int(user["user_id"])


def _fetch_one(db: MySQLConnection, sql: str, params: tuple[Any, ...]) -> dict[str, Any] | None:
    """Run a single-row lookup and end the implicit transaction it opens."""
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(sql, params)
        return cursor.fetchone()
    except Error:
        logger.exception("Access check query failed")
        raise HTTPException(status_code=500, detail="Could not verify access.") from None
    finally:
        cursor.close()
        db.commit()


def _deny() -> HTTPException:
    return HTTPException(status_code=403, detail="You do not have access to this course.")


def has_offering_access(db: MySQLConnection, user: User, offering_id: int) -> bool:
    """True if the user administers, teaches, assists in, or is enrolled in the offering."""
    role = user["role"].lower()
    if role == "admin":
        return True
    queries = {
        "instructor": (
            "SELECT 1 AS ok FROM courseoffering o JOIN instructor i ON i.instructor_id = o.instructor_id "
            "WHERE o.offering_id = %s AND i.user_id = %s"
        ),
        "ta": (
            "SELECT 1 AS ok FROM ta_assignment a JOIN teachingassistant t ON t.ta_id = a.ta_id "
            "WHERE a.offering_id = %s AND t.user_id = %s"
        ),
        "student": (
            "SELECT 1 AS ok FROM enrollment e JOIN student s ON s.student_id = e.student_id "
            "WHERE e.offering_id = %s AND s.user_id = %s"
        ),
    }
    sql = queries.get(role)
    return bool(sql and _fetch_one(db, sql, (offering_id, user["user_id"])))


def require_offering_access(db: MySQLConnection, user: User, offering_id: int | None) -> None:
    """Raise 403 unless the user may access the course offering."""
    if offering_id is None or not has_offering_access(db, user, offering_id):
        raise _deny()


def _offering(db: MySQLConnection, sql: str, key: int, not_found: str) -> int:
    row = _fetch_one(db, sql, (key,))
    if row is None:
        raise HTTPException(status_code=404, detail=not_found)
    return int(row["offering_id"])


def require_assignment_access(db: MySQLConnection, user: User, assignment_id: int) -> None:
    """Raise 404 for an unknown assignment, 403 if the user has no access to its course."""
    offering = _offering(
        db, "SELECT offering_id FROM assignment WHERE assignment_id = %s", assignment_id, "Assignment not found."
    )
    require_offering_access(db, user, offering)


def require_submission_access(db: MySQLConnection, user: User, submission_id: int) -> None:
    """Raise 404 for an unknown submission, 403 if the user has no access to its course."""
    offering = _offering(
        db,
        "SELECT a.offering_id FROM submission s JOIN assignment a ON a.assignment_id = s.assignment_id "
        "WHERE s.submission_id = %s",
        submission_id,
        f"Submission {submission_id} not found.",
    )
    require_offering_access(db, user, offering)


def require_enrollment_access(db: MySQLConnection, user: User, enrollment_id: int) -> None:
    """Raise 404 for an unknown enrollment, 403 if the user has no access to its course."""
    offering = _offering(
        db, "SELECT offering_id FROM enrollment WHERE enrollment_id = %s", enrollment_id, "Enrollment not found"
    )
    require_offering_access(db, user, offering)


def require_ta_assignment_access(db: MySQLConnection, user: User, ta_assignment_id: int) -> None:
    """Raise 404 for an unknown TA assignment, 403 if the user has no access to its course."""
    offering = _offering(
        db,
        "SELECT offering_id FROM ta_assignment WHERE ta_assignment_id = %s",
        ta_assignment_id,
        "TA Assignment not found",
    )
    require_offering_access(db, user, offering)


def require_report_access(db: MySQLConnection, user: User, report_id: int) -> None:
    """Raise 404 for an unknown similarity report, 403 if the user has no access to its course."""
    offering = _offering(
        db,
        "SELECT a.offering_id FROM similarityreport r "
        "JOIN submission s ON s.submission_id = r.new_submission_id "
        "JOIN assignment a ON a.assignment_id = s.assignment_id WHERE r.report_id = %s",
        report_id,
        f"Report {report_id} not found.",
    )
    require_offering_access(db, user, offering)


def require_file_access(db: MySQLConnection, user: User, file_path: str) -> None:
    """Raise 404 unless ``file_path`` belongs to a submission the user may access (admins pass)."""
    if _is_admin(user):
        return
    row = _fetch_one(
        db,
        "SELECT a.offering_id FROM submission s JOIN assignment a ON a.assignment_id = s.assignment_id "
        "WHERE s.file_path = %s LIMIT 1",
        (file_path,),
    )
    if row is None:
        raise HTTPException(status_code=404, detail="File not found.")
    require_offering_access(db, user, int(row["offering_id"]))
