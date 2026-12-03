"""Serve the built React app from FastAPI, for single-container deployments."""

import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

logger = logging.getLogger(__name__)


def mount_frontend(app: FastAPI, directory: str | Path) -> bool:
    """Serve a built single-page app at ``/``.

    Real files (``/static/...``, ``/favicon.ico``) are returned as they are. Any other
    path returns ``index.html`` so client-side routes such as ``/instructor`` survive a
    page refresh. Paths under ``/api`` are never rewritten, so a wrong API URL is still a 404.

    Args:
        app: The application. Call this *after* all API routes are registered.
        directory: The ``build`` folder produced by ``npm run build``.

    Returns:
        True if the folder was mounted, False if it does not contain a build.
    """
    root = Path(directory).resolve()
    index = root / "index.html"
    if not index.is_file():
        logger.warning("FRONTEND_DIR %s has no index.html; the website is not served", root)
        return False

    if (root / "static").is_dir():
        app.mount("/static", StaticFiles(directory=root / "static"), name="frontend-assets")

    @app.get("/{path:path}", include_in_schema=False)
    def serve_frontend(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = (root / path).resolve()
        if path and candidate.is_file() and candidate.is_relative_to(root):
            return FileResponse(candidate)
        return FileResponse(index)

    logger.info("Serving the website from %s", root)
    return True
