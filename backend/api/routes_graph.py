"""Collusion-detection endpoints.

Frontend contract (D3.js force graph / Cytoscape.js)
----------------------------------------------------
``GET /api/graph/assignment/{assignment_id}/network?threshold=0.4``::

    {
      "assignment_id": 17,
      "threshold": 0.4,
      "nodes": [
        {
          "id": 64,                          // same as submission_id; use as the node key
          "submission_id": 64,
          "student_name": "Asha Rao",
          "submitted_at": "2026-04-18T21:56:13",   // ISO 8601, may be null
          "similarity_score": 0.93,          // highest similarity to any other submission (0-1)
          "community_id": 2                  // Louvain community; equal ids = same group
        }
      ],
      "edges": [
        {
          "source": 63, "target": 64,        // node ids (use .id() in Cytoscape, forceLink in D3)
          "weight": 0.93,                    // similarity 0-1; use for edge width / link strength
          "severity": "HIGH",                // "HIGH" (>= 0.6) or "MEDIUM" (>= 0.4)
          "color": "#dc2626"                 // red for HIGH, amber (#f59e0b) for MEDIUM
        }
      ]
    }

``GET /api/graph/submission/{submission_id}`` returns what the node panel shows::

    {
      "submission_id": 64, "assignment_id": 17,
      "student_name": "Asha Rao", "roll_number": "2026CS014",
      "submitted_at": "2026-04-18T21:56:13", "is_late": false,
      "file_name": "17_14.txt", "file_type": ".txt",
      "content": "full text of the submission",   // null if the file cannot be read
      "content_error": null,                       // reason when content is null
      "matches": [                                 // most similar other submissions, best first
        {"submission_id": 63, "student_name": "Ben Roy", "similarity": 0.93}
      ]
    }

``GET /api/graph/assignment/{assignment_id}/collusion?threshold=0.4``
returns the same ``nodes`` and ``edges`` under ``graph`` plus::

    {
      "assignment_id": 17,
      "total_submissions": 12,
      "communities": [
        {
          "community_size": 3,
          "members": [61, 63, 64],
          "source_submission_id": 61,         // earliest submission: the probable original
          "source_submitted_at": "2026-04-18T21:50:09",
          "copy_chain": [                     // directed edges: from the earlier to the later copy
            {"from": 61, "to": 63, "similarity": 0.95}
          ],
          "average_similarity": 0.91,
          "risk_level": "HIGH"                // "HIGH" | "MEDIUM" | "LOW"
        }
      ],
      "graph": { "nodes": [...], "edges": [...] },
      "source": "stored_reports"              // or "recomputed" with ?recompute=true
    }

Access: administrators, and the instructors and TAs of the assignment's course. Anyone else gets 403.

Scores are fractions between 0 and 1 (the database stores percentages; they
are divided by 100 here). By default the graph is built from the similarity
reports already saved by the background job, which is instant. Use
``recompute=true`` to re-run the whole engine pipeline on the stored files.
"""

import logging
import os
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from mysql.connector import Error, MySQLConnection

from core.collusion_detector import CollusionDetector
from core.exceptions import PlagiarismEngineError
from core.extraction import extract_display_text
from core.similarity_graph import SimilarityGraph

from . import settings
from .access import require_assignment_access, require_submission_access
from .database import get_db
from .security import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter()

SEVERITY_HIGH = 0.6
COLOR_HIGH = "#dc2626"
COLOR_MEDIUM = "#f59e0b"
_NO_TIME = datetime(9999, 12, 31)


def _load_assignment(db: MySQLConnection, assignment_id: int) -> tuple[list[dict[str, Any]], list[tuple[int, int, float]]]:
    """Fetch an assignment's submissions and its stored pairwise similarities (as fractions)."""
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT s.submission_id, s.submitted_at, s.file_path, st.name AS student_name
            FROM submission s JOIN student st ON st.student_id = s.student_id
            WHERE s.assignment_id = %s
            """,
            (assignment_id,),
        )
        submissions = cursor.fetchall()
        cursor.execute(
            """
            SELECT r.new_submission_id, r.old_submission_id, r.similarity_percentage
            FROM similarityreport r JOIN submission s ON s.submission_id = r.new_submission_id
            WHERE s.assignment_id = %s
            """,
            (assignment_id,),
        )
        pairs = [
            (row["new_submission_id"], row["old_submission_id"], min(1.0, float(row["similarity_percentage"]) / 100.0))
            for row in cursor.fetchall()
        ]
    except Error:
        logger.exception("Could not load assignment %s", assignment_id)
        raise HTTPException(status_code=500, detail="Could not load submissions.") from None
    finally:
        cursor.close()
    return submissions, pairs


def _build_graph(
    submissions: list[dict[str, Any]], pairs: list[tuple[int, int, float]], threshold: float
) -> SimilarityGraph:
    """Build the similarity graph with student and time attributes on each node."""
    graph = SimilarityGraph(threshold)
    for row in submissions:
        submitted = row["submitted_at"]
        graph.add_node(
            row["submission_id"],
            submission_id=row["submission_id"],
            student_name=row["student_name"],
            submitted_at=submitted.isoformat() if submitted else None,
            similarity_score=0.0,
        )
    known = {row["submission_id"] for row in submissions}
    graph.add_edges([p for p in pairs if p[0] in known and p[1] in known])
    return graph


def _graph_payload(graph: SimilarityGraph, communities: dict[int, int]) -> dict[str, Any]:
    """Serialise the graph with the node and edge attributes the frontend needs."""
    nx_graph = graph.get_graph()
    for node in nx_graph.nodes:
        weights = [d["weight"] for _, _, d in nx_graph.edges(node, data=True)]
        nx_graph.nodes[node]["similarity_score"] = round(max(weights), 4) if weights else 0.0
        nx_graph.nodes[node]["community_id"] = communities.get(node)
    data = graph.to_dict()
    for edge in data["edges"]:
        high = edge["weight"] >= SEVERITY_HIGH
        edge["weight"] = round(edge["weight"], 4)
        edge["severity"] = "HIGH" if high else "MEDIUM"
        edge["color"] = COLOR_HIGH if high else COLOR_MEDIUM
    return data


@router.get("/assignment/{assignment_id}/network")
def get_network(
    assignment_id: int,
    threshold: float = Query(0.4, ge=0.0, le=1.0),
    db: MySQLConnection = Depends(get_db),
    current_user: dict = Depends(get_current_user),
) -> dict[str, Any]:
    """Return the submission similarity network for D3.js / Cytoscape.js rendering."""
    require_assignment_access(db, current_user, assignment_id)
    submissions, pairs = _load_assignment(db, assignment_id)
    graph = _build_graph(submissions, pairs, threshold)
    communities = CollusionDetector(graph).detect_communities()
    return {"assignment_id": assignment_id, "threshold": threshold, **_graph_payload(graph, communities)}


@router.get("/assignment/{assignment_id}/collusion")
def get_collusion(
    assignment_id: int,
    threshold: float = Query(0.4, ge=0.0, le=1.0),
    recompute: bool = False,
    db: MySQLConnection = Depends(get_db),
    current_user: dict = Depends(get_current_user),
) -> dict[str, Any]:
    """Detect groups of students who copied from each other, with probable sources and copy chains."""
    require_assignment_access(db, current_user, assignment_id)
    submissions, pairs = _load_assignment(db, assignment_id)
    timestamps = {r["submission_id"]: r["submitted_at"] or _NO_TIME for r in submissions}

    if recompute:
        from .services import _get_engine

        try:
            batch = _get_engine().compare_assignment_batch(
                assignment_id, [(r["submission_id"], r["file_path"], timestamps[r["submission_id"]]) for r in submissions]
            )
        except PlagiarismEngineError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        pairs = [(r.submission_id_a, r.submission_id_b, r.overall_similarity) for r in batch.all_results]
        source = "recomputed"
    else:
        source = "stored_reports"

    graph = _build_graph(submissions, pairs, threshold)
    detector = CollusionDetector(graph)
    groups = detector.get_collusion_groups()
    community_map = detector.detect_communities()
    return {
        "assignment_id": assignment_id,
        "total_submissions": len(submissions),
        "communities": [detector.summarize(group, timestamps) for group in groups],
        "graph": _graph_payload(graph, community_map),
        "source": source,
    }


@router.get("/submission/{submission_id}")
def get_submission(
    submission_id: int,
    db: MySQLConnection = Depends(get_db),
    current_user: dict = Depends(get_current_user),
) -> dict[str, Any]:
    """Return one submission with its text and its most similar submissions."""
    require_submission_access(db, current_user, submission_id)
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT s.submission_id, s.assignment_id, s.submitted_at, s.file_path, s.is_late,
                   st.name AS student_name, st.roll_number
            FROM submission s JOIN student st ON st.student_id = s.student_id
            WHERE s.submission_id = %s
            """,
            (submission_id,),
        )
        row = cursor.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Submission not found.")
        cursor.execute(
            """
            SELECT other.submission_id, st.name AS student_name, r.similarity_percentage
            FROM similarityreport r
            JOIN submission other
              ON other.submission_id = IF(r.new_submission_id = %s, r.old_submission_id, r.new_submission_id)
            JOIN student st ON st.student_id = other.student_id
            WHERE r.new_submission_id = %s OR r.old_submission_id = %s
            ORDER BY r.similarity_percentage DESC LIMIT 10
            """,
            (submission_id, submission_id, submission_id),
        )
        matches = [
            {
                "submission_id": m["submission_id"],
                "student_name": m["student_name"],
                "similarity": round(min(1.0, float(m["similarity_percentage"]) / 100.0), 4),
            }
            for m in cursor.fetchall()
        ]
    except Error:
        logger.exception("Could not load submission %s", submission_id)
        raise HTTPException(status_code=500, detail="Could not load the submission.") from None
    finally:
        cursor.close()

    content, content_error = _read_submission(row["file_path"])
    submitted = row["submitted_at"]
    return {
        "submission_id": row["submission_id"],
        "assignment_id": row["assignment_id"],
        "student_name": row["student_name"],
        "roll_number": row["roll_number"],
        "submitted_at": submitted.isoformat() if submitted else None,
        "is_late": bool(row["is_late"]),
        "file_name": os.path.basename(row["file_path"] or ""),
        "file_type": os.path.splitext(row["file_path"] or "")[1].lower(),
        "content": content,
        "content_error": content_error,
        "matches": matches,
    }


def _read_submission(file_path: str | None) -> tuple[str | None, str | None]:
    """Read a submission's text, but only from inside the upload directory."""
    if not file_path:
        return None, "No file is recorded for this submission."
    resolved = os.path.realpath(file_path)
    uploads = str(settings.UPLOAD_DIR.resolve())
    if not resolved.startswith(uploads + os.sep) or not os.path.isfile(resolved):
        return None, "The file is no longer available on the server."
    try:
        return extract_display_text(resolved), None
    except PlagiarismEngineError as exc:
        return None, str(exc)
