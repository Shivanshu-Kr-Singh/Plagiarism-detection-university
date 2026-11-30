"""Teaching tools: a guarded SQL playground.

Disabled unless ``ENABLE_DEMO_TOOLS=true``. Every role can *read*; only
administrators can run data-modifying statements, and DDL is blocked for all.
"""

import datetime
import decimal
import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from mysql.connector import Error, MySQLConnection
from pydantic import BaseModel

from . import settings
from .database import get_db
from .security import get_current_user


def _require_tools_enabled() -> None:
    if not settings.ENABLE_DEMO_TOOLS:
        raise HTTPException(status_code=404, detail="Not found")


router = APIRouter(dependencies=[Depends(_require_tools_enabled)])

_READ_ONLY = re.compile(r"^\s*(SELECT|SHOW|DESCRIBE|DESC|EXPLAIN)\b", re.IGNORECASE)
_FORBIDDEN = re.compile(
    r"\b(DROP|TRUNCATE|ALTER|CREATE|GRANT|REVOKE|RENAME|LOAD|OUTFILE|DUMPFILE)\b", re.IGNORECASE
)


class RunQueryRequest(BaseModel):
    sql: str


def _serialize(value: Any) -> Any:
    if isinstance(value, (datetime.datetime, datetime.date)):
        return str(value)
    if isinstance(value, decimal.Decimal):
        return float(value)
    return value


@router.post("/run-query")
def run_query(
    req: RunQueryRequest,
    db: MySQLConnection = Depends(get_db),
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Run one SQL statement and return rows (reads) or the affected-row count (writes)."""
    sql = req.sql.strip().rstrip(";")
    if not sql:
        raise HTTPException(status_code=400, detail="Query cannot be empty.")
    if ";" in sql:
        raise HTTPException(status_code=400, detail="Only one statement per request is allowed.")
    if _FORBIDDEN.search(sql):
        raise HTTPException(status_code=403, detail="DDL and file operations are not allowed here.")

    is_read = bool(_READ_ONLY.match(sql))
    if not is_read and user["role"].lower() != "admin":
        raise HTTPException(status_code=403, detail="Only administrators can run write queries.")

    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(sql)
        if is_read:
            rows = [{k: _serialize(v) for k, v in row.items()} for row in cursor.fetchall()]
            return {
                "type": "select",
                "columns": list(rows[0].keys()) if rows else [],
                "rows": rows,
                "row_count": len(rows),
            }
        db.commit()
        return {
            "type": "write",
            "affected_rows": cursor.rowcount,
            "message": f"Query executed successfully. {cursor.rowcount} row(s) affected.",
        }
    except Error as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"SQL Error: {e}") from None
    finally:
        cursor.close()
