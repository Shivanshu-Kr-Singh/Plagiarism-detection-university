"""MySQL connection helpers. Credentials come from the environment."""

import logging
from collections.abc import Iterator
from typing import Any

import mysql.connector
from fastapi import HTTPException
from mysql.connector import Error

from . import settings

logger = logging.getLogger(__name__)


def get_db_connection() -> Any | None:
    """Open a connection to the configured MySQL database.

    Returns:
        A connected ``MySQLConnection``, or ``None`` if the connection failed.
    """
    try:
        connection = mysql.connector.connect(
            host=settings.DB_HOST,
            port=settings.DB_PORT,
            database=settings.DB_NAME,
            user=settings.DB_USER,
            password=settings.DB_PASSWORD,
        )
        if connection.is_connected():
            return connection
    except Error as exc:
        logger.error("Could not connect to MySQL at %s:%s: %s", settings.DB_HOST, settings.DB_PORT, exc)
    return None


def fetch_submission_details(submission_id: int) -> dict[str, Any] | None:
    """Get the assignment ID and file path of a submission."""
    conn = get_db_connection()
    if not conn:
        return None
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT assignment_id, file_path FROM submission WHERE submission_id = %s",
            (submission_id,),
        )
        return cursor.fetchone()
    finally:
        cursor.close()
        conn.close()


def fetch_past_submissions(assignment_id: int, current_submission_id: int) -> list[dict[str, Any]]:
    """Fetch submissions of an assignment that have not yet been compared with the current one."""
    conn = get_db_connection()
    if not conn:
        return []
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT s.submission_id, s.file_path
            FROM submission s
            WHERE s.assignment_id = %s
              AND s.submission_id != %s
              AND NOT EXISTS (
                  SELECT 1 FROM similarityreport r
                  WHERE (r.new_submission_id = %s AND r.old_submission_id = s.submission_id)
                     OR (r.new_submission_id = s.submission_id AND r.old_submission_id = %s)
              )
            """,
            (assignment_id, current_submission_id, current_submission_id, current_submission_id),
        )
        return cursor.fetchall()
    finally:
        cursor.close()
        conn.close()


def save_similarity_report(
    new_sub_id: int, old_sub_id: int, similarity_score: float, threshold: float = 75.00
) -> bool:
    """Insert a similarity result. Returns False if the insert failed."""
    conn = get_db_connection()
    if not conn:
        return False
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO similarityreport
                (new_submission_id, old_submission_id, similarity_percentage, threshold_used)
            VALUES (%s, %s, %s, %s)
            """,
            (new_sub_id, old_sub_id, similarity_score, threshold),
        )
        conn.commit()
    except Error:
        logger.exception("Could not insert similarity report (%s, %s)", new_sub_id, old_sub_id)
        return False
    finally:
        cursor.close()
        conn.close()
    return True


def get_db() -> Iterator[Any]:
    """FastAPI dependency that yields a connection and always closes it."""
    conn = get_db_connection()
    if conn is None:
        raise HTTPException(status_code=503, detail="Database connection failed")
    try:
        yield conn
    finally:
        if conn.is_connected():
            conn.close()
