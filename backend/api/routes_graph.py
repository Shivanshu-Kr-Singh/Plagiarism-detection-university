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
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from mysql.connector import Error, MySQLConnection

from core.collusion_detector import CollusionDetector
from core.exceptions import PlagiarismEngineError
from core.similarity_graph import SimilarityGraph

from .access import require_assignment_access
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
