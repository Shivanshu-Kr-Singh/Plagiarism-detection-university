"""Explainability endpoint: why was this pair flagged?"""

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from mysql.connector import Error, MySQLConnection
from pydantic import BaseModel

from core.exceptions import PlagiarismEngineError
from core.explainer import PlagiarismExplainer

from .access import require_submission_access
from .database import get_db
from .security import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter()


class ExplainRequest(BaseModel):
    """Two submissions to compare and explain."""

    submission_id_a: int
    submission_id_b: int


@router.post("/compare")
def explain_comparison(
    req: ExplainRequest,
    db: MySQLConnection = Depends(get_db),
    current_user: dict = Depends(get_current_user),
) -> dict[str, Any]:
    """Compare two submissions of the same assignment and explain the score.

    Returns the Shapley explanation: the final score, the contribution of each
    signal, a plain-English reason and the dominant kind of similarity.
    """
    if req.submission_id_a == req.submission_id_b:
        raise HTTPException(status_code=400, detail="Choose two different submissions.")
    require_submission_access(db, current_user, req.submission_id_a)
    require_submission_access(db, current_user, req.submission_id_b)
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT submission_id, assignment_id, file_path FROM submission WHERE submission_id IN (%s, %s)",
            (req.submission_id_a, req.submission_id_b),
        )
        rows = {r["submission_id"]: r for r in cursor.fetchall()}
    except Error:
        logger.exception("Could not load submissions for explanation")
        raise HTTPException(status_code=500, detail="Could not load submissions.") from None
    finally:
        cursor.close()

    if len(rows) != 2:
        raise HTTPException(status_code=404, detail="One or both submissions were not found.")
    a, b = rows[req.submission_id_a], rows[req.submission_id_b]
    if a["assignment_id"] != b["assignment_id"]:
        raise HTTPException(status_code=400, detail="Submissions belong to different assignments.")

    from .services import _get_engine

    try:
        return PlagiarismExplainer(_get_engine()).explain_score(a["file_path"], b["file_path"])
    except PlagiarismEngineError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
