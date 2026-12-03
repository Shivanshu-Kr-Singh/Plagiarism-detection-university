"""Central, environment-driven configuration.

Values come from real environment variables first and from a ``.env`` file
(searched upward from this file, so the repository-root ``.env`` is found) as
a fallback. Nothing secret is hardcoded.
"""

import os
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv(usecwd=False))

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _list(name: str, default: str) -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


# --- Database ------------------------------------------------------------
DB_HOST: str = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT: int = int(os.getenv("DB_PORT", "3306"))
DB_NAME: str = os.getenv("DB_NAME", "project_db")
DB_USER: str = os.getenv("DB_USER", "root")
DB_PASSWORD: str = os.getenv("DB_PASSWORD", "")

# --- Auth ----------------------------------------------------------------
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))
BCRYPT_ROUNDS: int = int(os.getenv("BCRYPT_ROUNDS", "12"))


def get_jwt_secret() -> str:
    """Return the JWT signing key, refusing to run with a missing or weak one."""
    secret = os.getenv("JWT_SECRET", "")
    if len(secret) < 32:
        raise RuntimeError(
            "JWT_SECRET must be set to a random string of at least 32 characters. "
            'Generate one with: python -c "import secrets; print(secrets.token_urlsafe(48))"'
        )
    return secret


# --- HTTP ----------------------------------------------------------------
# Comma-separated list. Add your deployed frontend origin in production.
CORS_ORIGINS: list[str] = _list("CORS_ORIGINS", "http://localhost:3000")

# --- Storage -------------------------------------------------------------
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(BACKEND_DIR / "data" / "uploads")))
REPORTS_DIR = Path(os.getenv("REPORTS_DIR", str(BACKEND_DIR / "data" / "reports")))

# --- Feature flags -------------------------------------------------------
# The SQL playground and lock/transaction demo are teaching tools. They are
# off unless explicitly enabled.
ENABLE_DEMO_TOOLS: bool = _bool("ENABLE_DEMO_TOOLS", False)

# Heavy optional models (CodeBERT ~500 MB download, PDG graph network).
USE_CODEBERT: bool = _bool("USE_CODEBERT", False)
USE_GNN: bool = _bool("USE_GNN", False)

# Public read-only demo: every write is refused except login and "explain this flag".
DEMO_MODE: bool = _bool("DEMO_MODE", False)
# Folder with the built React app. When set, the API also serves the website (single-container deployments).
FRONTEND_DIR: str = os.getenv("FRONTEND_DIR", "")

LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()
