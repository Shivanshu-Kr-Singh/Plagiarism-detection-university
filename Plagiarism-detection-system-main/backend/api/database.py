import mysql.connector
from mysql.connector import Error
from fastapi import HTTPException

def get_db_connection():
    """Establishes a connection to the project_db."""
    try:
        connection = mysql.connector.connect(
            host='127.0.0.1',
            database='project_db',
            user='root',
            password='Daksh'
        )
        if connection.is_connected():
            return connection
    except Error as e:
        print(f"Error while connecting to MySQL: {e}")
        return None

def fetch_submission_details(submission_id):
    """Gets the file path and assignment ID for the new submission."""
    conn = get_db_connection()
    if not conn: return None
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT assignment_id, file_path FROM submission WHERE submission_id = %s", (submission_id,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()
    return result

def fetch_past_submissions(assignment_id, current_submission_id):
    """Fetches submissions for an assignment, excluding pairs I've already compared."""
    conn = get_db_connection()
    if not conn: return []
    cursor = conn.cursor(dictionary=True)

    # Get all other submissions for this assignment
    cursor.execute(
        "SELECT submission_id, file_path FROM submission WHERE assignment_id = %s AND submission_id != %s",
        (assignment_id, current_submission_id)
    )
    all_subs = cursor.fetchall()

    filtered = []
    for sub in all_subs:
        cursor.execute(
            """SELECT report_id FROM similarityreport
               WHERE (new_submission_id = %s AND old_submission_id = %s)
                  OR (new_submission_id = %s AND old_submission_id = %s)""",
            (current_submission_id, sub['submission_id'],
             sub['submission_id'], current_submission_id)
        )
        if not cursor.fetchone():
            filtered.append(sub)

    cursor.close()
    conn.close()
    return filtered

def save_similarity_report(new_sub_id, old_sub_id, similarity_score, threshold=75.00):
    """Saves ML results to the database."""
    conn = get_db_connection()
    if not conn: return False
    cursor = conn.cursor()

    least = min(new_sub_id, old_sub_id)
    greatest = max(new_sub_id, old_sub_id)

    query = """
        INSERT INTO similarityreport
            (new_submission_id, old_submission_id, similarity_percentage, threshold_used)
        VALUES (%s, %s, %s, %s)
    """
    try:
        cursor.execute(query, (new_sub_id, old_sub_id, similarity_score, threshold))
        conn.commit()
    except Error as e:
        print(f"DB Error inserting report: {e}")
        return False
    finally:
        cursor.close()
        conn.close()
    return True

def get_db():
    """FastAPI dependency that yields a database connection and ensures it is closed."""
    conn = get_db_connection()
    if conn is None:
        raise HTTPException(status_code=500, detail="Database connection failed")
    try:
        yield conn
    finally:
        if conn.is_connected():
            conn.close()
