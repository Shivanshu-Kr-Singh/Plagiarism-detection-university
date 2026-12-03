import logging
from typing import Any

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import settings
from .database import get_db_connection
from .frontend import mount_frontend
from .routes_admin import router as admin_router
from .routes_auth import router as auth_router
from .routes_explain import router as explain_router
from .routes_graph import router as graph_router
from .routes_instructor import router as instructor_router
from .routes_student import router as student_router
from .routes_ta import router as ta_router
from .routes_tools import router as tools_router
from .security import require_roles

logging.basicConfig(
    level=settings.LOG_LEVEL,
    format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
)

app = FastAPI(
    title="Plagiarism LMS API",
    description="Backend for the University LMS with ML-based Plagiarism Detection",
    version="1.1.0",
)

# Origins come from CORS_ORIGINS (comma-separated); defaults to the local dev server.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],  # lets the frontend read the file name of a download
)


# In a public demo nothing may change. Reads, signing in and "explain this flag" (which only
# computes a score) stay available; every other write is refused before it reaches a route.
_DEMO_WRITABLE = {"/api/login", "/api/explain/compare"}


@app.middleware("http")
async def read_only_demo(request: Request, call_next):
    is_write = request.method not in {"GET", "HEAD", "OPTIONS"}
    if settings.DEMO_MODE and is_write and request.url.path not in _DEMO_WRITABLE:
        return JSONResponse(status_code=403, content={"detail": "This is a read-only demo. Changes are disabled."})
    return await call_next(request)


@app.get("/api", include_in_schema=False)
@app.get("/", include_in_schema=False)
def read_root() -> dict[str, str]:
    # "/" is replaced by the website when FRONTEND_DIR is set (see mount_frontend below)
    return {"message": "Welcome to the Plagiarism LMS API. The system is running."}


@app.get("/health", tags=["Health"])
def health() -> dict[str, Any]:
    """Liveness/readiness probe used by Docker. Reports database reachability."""
    conn = get_db_connection()
    db_ok = conn is not None
    if conn is not None:
        conn.close()
    return {"status": "ok" if db_ok else "degraded", "database": "up" if db_ok else "down"}


# Role-based access control is enforced here, once per router, so a new endpoint
# can never be added to a router without inheriting its role requirement.
app.include_router(auth_router, prefix="/api", tags=["Authentication"])
app.include_router(
    admin_router, prefix="/api/admin", tags=["Admin"],
    dependencies=[Depends(require_roles("Admin"))],
)
app.include_router(
    instructor_router, prefix="/api/instructor", tags=["Instructor"],
    dependencies=[Depends(require_roles("Instructor", "Admin"))],
)
app.include_router(
    ta_router, prefix="/api/ta", tags=["Teaching Assistant"],
    dependencies=[Depends(require_roles("TA", "Instructor", "Admin"))],
)
app.include_router(
    student_router, prefix="/api/student", tags=["Student"],
    dependencies=[Depends(require_roles("Student", "Admin"))],
)
app.include_router(tools_router, prefix="/api/tools", tags=["Demo tools"])
app.include_router(
    graph_router, prefix="/api/graph", tags=["Collusion graph"],
    dependencies=[Depends(require_roles("TA", "Instructor", "Admin"))],
)
app.include_router(
    explain_router, prefix="/api/explain", tags=["Explainability"],
    dependencies=[Depends(require_roles("TA", "Instructor", "Admin"))],
)

if settings.FRONTEND_DIR:
    # Must come last: it answers every path that no route above claimed.
    app.router.routes[:] = [r for r in app.router.routes if getattr(r, "path", None) != "/"]
    mount_frontend(app, settings.FRONTEND_DIR)
