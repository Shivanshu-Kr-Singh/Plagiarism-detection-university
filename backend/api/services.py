import logging
import os
import sys

from . import settings

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

logger = logging.getLogger(__name__)


# ── Storage paths (configured through UPLOAD_DIR / REPORTS_DIR) ────────────────
def get_upload_dir() -> str:
    """Return the submissions directory, creating it if needed."""
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    return str(settings.UPLOAD_DIR)


def get_reports_dir() -> str:
    """Return the HTML reports directory, creating it if needed."""
    settings.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    return str(settings.REPORTS_DIR)


# ── Lazy imports (avoid circular import issues in background tasks) ─────────────

def _get_engine():
    """Lazy-load the ML engine so it's only initialized once."""
    if not hasattr(_get_engine, '_instance'):
        from core.engine import EngineConfig, PlagiarismEngine
        _get_engine._instance = PlagiarismEngine(
            EngineConfig(use_codebert=settings.USE_CODEBERT, use_gnn=settings.USE_GNN)
        )
    return _get_engine._instance


def _get_db():
    """Get a fresh DB connection for background tasks."""
    from api.database import get_db_connection
    return get_db_connection()


# ── Background task ────────────────────────────────────────────────────────────

def run_batch_plagiarism_check(new_submission_id: int):
    """
    Background task: compares a new submission against all previous submissions
    for the same assignment. Generates and saves an HTML report for every pair.
    """
    print(f"[ML] Starting plagiarism check for submission #{new_submission_id}")

    conn = _get_db()
    if not conn:
        print("[ML] DB connection failed.")
        return

    cursor = conn.cursor(dictionary=True)
    try:
        # 1. Get new submission details
        cursor.execute(
            "SELECT assignment_id, file_path FROM submission WHERE submission_id = %s",
            (new_submission_id,)
        )
        new_sub = cursor.fetchone()
        if not new_sub:
            print(f"[ML] Submission {new_submission_id} not found in DB.")
            return

        new_file_path = new_sub['file_path']
        assignment_id = new_sub['assignment_id']

        # 2. Get default threshold (75 if column doesn't exist)
        threshold = 75.0
        try:
            cursor.execute(
                "SELECT plagiarism_threshold FROM assignment WHERE assignment_id = %s",
                (assignment_id,)
            )
            row = cursor.fetchone()
            if row and row.get('plagiarism_threshold') is not None:
                threshold = float(row['plagiarism_threshold'])
        except Exception:
            pass  # column doesn't exist, use default

        # 3. Get all other submissions for this assignment (skip already-compared pairs)
        cursor.execute(
            "SELECT submission_id, file_path FROM submission WHERE assignment_id = %s AND submission_id != %s",
            (assignment_id, new_submission_id)
        )
        all_subs = cursor.fetchall()

        past_submissions = []
        for sub in all_subs:
            # Check both directions — the unique constraint is on unordered pair
            cursor.execute(
                """SELECT report_id FROM similarityreport
                   WHERE (new_submission_id = %s AND old_submission_id = %s)
                      OR (new_submission_id = %s AND old_submission_id = %s)""",
                (new_submission_id, sub['submission_id'],
                 sub['submission_id'], new_submission_id)
            )
            if not cursor.fetchone():
                past_submissions.append(sub)

        if not past_submissions:
            print(f"[ML] No new pairs to compare for assignment {assignment_id}.")
            return

        engine = _get_engine()
        reports_dir = get_reports_dir()
        results_logged = 0

        for old_sub in past_submissions:
            old_file_path = old_sub['file_path']

            if not os.path.exists(new_file_path):
                print(f"[ML] New file missing: {new_file_path}")
                continue
            if not os.path.exists(old_file_path):
                print(f"[ML] Old file missing: {old_file_path}")
                continue

            # Run ML comparison
            try:
                report = engine.compare_two_files(new_file_path, old_file_path)
            except Exception:  # boundary: one bad pair must not abort the whole batch
                logger.exception("Unexpected engine failure for %s vs %s", new_submission_id, old_sub['submission_id'])
                continue

            if "error" in report:
                print(f"[ML] Engine error comparing {new_submission_id} vs {old_sub['submission_id']}: {report['error']}")
                continue

            score_str = report.get('overall_similarity', '0%').replace('%', '')
            try:
                score_float = float(score_str)
            except ValueError:
                continue

            # Generate and save HTML report to disk
            report_filename = f"{new_submission_id}_{old_sub['submission_id']}.html"
            report_path = os.path.join(reports_dir, report_filename)
            try:
                from utils.visualizer import PlagiarismVisualizer
                viz = PlagiarismVisualizer()
                viz.generate_report(new_file_path, old_file_path, report, output_path=report_path)
                print(f"[ML] Report saved: {report_path}")
            except Exception as e:
                print(f"[ML] Visualizer error: {e}")
                report_path = None

            # Save to similarityreport table — least_id/greatest_id are GENERATED columns
            try:
                ins = conn.cursor()
                ins.execute(
                    """INSERT INTO similarityreport
                       (new_submission_id, old_submission_id, similarity_percentage, threshold_used)
                       VALUES (%s, %s, %s, %s)""",
                    (new_submission_id, old_sub['submission_id'], score_float, threshold)
                )
                conn.commit()
                ins.close()
                results_logged += 1
                print(f"[ML] ✓ Saved: #{new_submission_id} vs #{old_sub['submission_id']} = {score_float}%")
            except Exception as e:
                try: conn.rollback()
                except Exception: pass
                err_str = str(e)
                if '1062' in err_str or 'Duplicate' in err_str:
                    # Pair already exists (inserted from the other direction) — skip silently
                    print(f"[ML] ⚠ Pair #{new_submission_id}/{old_sub['submission_id']} already in DB — skipping")
                else:
                    print(f"[ML] ✗ DB insert FAILED: {e}")

        print(f"[ML] Done. Saved {results_logged}/{len(past_submissions)} reports.")

    except Exception as e:
        print(f"[ML] Unexpected error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        cursor.close()
        conn.close()


async def process_student_upload(file, assignment_id: int, student_id: int) -> str:
    """
    Saves the uploaded file as {assignment_id}_{student_id}.ext
    Returns the absolute file path.
    """
    upload_dir = get_upload_dir()
    file_ext = os.path.splitext(file.filename)[1] if file.filename else ".bin"
    filename = f"{assignment_id}_{student_id}{file_ext}"
    saved_path = os.path.join(upload_dir, filename)

    content = await file.read()
    with open(saved_path, "wb") as f:
        f.write(content)

    logger.info("Saved upload %s", saved_path)
    return saved_path
